"""OpenAI API coding: synchronous (concurrent, resumable) and Batch API modes.

Every (article, run) produces one JSON line in <run_dir>/results.jsonl with the
parsed output plus full provenance (model snapshot, system_fingerprint,
prompt fingerprint, token usage, QC findings). Re-running the same command
skips everything already coded successfully, so interrupted jobs can resume.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from .data import read_jsonl, records_to_wide
from .prompt import build_messages, build_system_prompt, build_schema, prompt_fingerprint, response_format
from .qc import check_output
from .task import ROOT, Task

OK_STATUSES = ("ok", "prefiltered")
SEP = "||"   # custom_id separator for the Batch API: "<article_id>||<run>"


# ---------------------------------------------------------------------------
# Client / request
# ---------------------------------------------------------------------------

def load_dotenv(path: Path = ROOT / ".env") -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def make_client(ocfg: dict):
    from openai import OpenAI  # imported lazily so offline steps need no openai package

    load_dotenv()
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set (put it in .env in the repository root or the environment).")
    return OpenAI(timeout=ocfg.get("timeout", 180), max_retries=ocfg.get("max_retries", 5))


def is_reasoning_model(model: str, ocfg: dict) -> bool:
    prefixes = ocfg.get("reasoning_model_prefixes", ["o1", "o3", "o4", "gpt-5", "gpt-6"])
    return any(model.startswith(p) for p in prefixes)


def request_body(task: Task, article: dict, ocfg: dict, system_prompt: str, rf: dict) -> dict:
    model = ocfg["model"]
    body: dict[str, Any] = {
        "model": model,
        "messages": build_messages(task, article, system_prompt),
        "response_format": rf,
    }
    reasoning = is_reasoning_model(model, ocfg)
    if ocfg.get("temperature") is not None and not reasoning:
        body["temperature"] = ocfg["temperature"]
    if ocfg.get("top_p") is not None and not reasoning:
        body["top_p"] = ocfg["top_p"]
    if ocfg.get("seed") is not None:
        body["seed"] = ocfg["seed"]
    if ocfg.get("reasoning_effort") and reasoning:
        body["reasoning_effort"] = ocfg["reasoning_effort"]
    if ocfg.get("max_completion_tokens"):
        body["max_completion_tokens"] = ocfg["max_completion_tokens"]
    body.update(ocfg.get("extra_body") or {})
    return body


# ---------------------------------------------------------------------------
# Response -> record
# ---------------------------------------------------------------------------

def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def base_record(task: Task, article_id: str, run: int, ocfg: dict, fp: str, mode: str) -> dict:
    return {
        "article_id": article_id,
        "run": run,
        "task": task.name,
        "task_version": task.version,
        "prompt_sha256": fp,
        "model_requested": ocfg.get("model"),
        "mode": mode,
        "timestamp": _now(),
    }


def parse_completion(task: Task, rec: dict, completion: dict) -> dict:
    """Fill a record from a chat.completions response (as a plain dict)."""
    usage = completion.get("usage") or {}
    rec.update(
        {
            "model": completion.get("model"),
            "system_fingerprint": completion.get("system_fingerprint"),
            "response_id": completion.get("id"),
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
                "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
            },
        }
    )
    choice = (completion.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    rec["finish_reason"] = choice.get("finish_reason")
    if msg.get("refusal"):
        rec.update(status="refusal", error=msg["refusal"], output=None)
        return rec
    content = msg.get("content") or ""
    try:
        output = json.loads(content)
    except json.JSONDecodeError as e:
        rec.update(status="invalid_json", error=f"{e} (finish_reason={rec['finish_reason']})", output=None, raw_content=content)
        return rec
    rec["qc"] = check_output(task, output, expected_id=rec["article_id"])
    schema_errors = [f for f in rec["qc"] if f["check"] == "schema"]
    rec["status"] = "schema_error" if schema_errors else "ok"
    rec["output"] = output
    return rec


def prefilter_record(task: Task, article: dict, rec: dict) -> Optional[dict]:
    """Apply a programmatic exclusion rule (e.g. screening rule E1) without calling the API."""
    pf = task.prefilter
    if not pf:
        return None
    n = len("".join(str(article.get("text", "")).split()))
    if n < pf.get("min_nonspace_chars", 0):
        rec.update(status="prefiltered", model=None, output={task.id_field: article["article_id"], "codes": dict(pf["codes"])}, qc=[], note=f"nonspace_chars={n}")
        return rec
    return None


# ---------------------------------------------------------------------------
# Synchronous mode
# ---------------------------------------------------------------------------

def latest_records(records: list[dict]) -> dict[tuple[str, int], dict]:
    """Latest record per (article_id, run); a successful record is never replaced by a failure."""
    out: dict[tuple[str, int], dict] = {}
    for r in records:
        key = (str(r["article_id"]), int(r.get("run", 1)))
        if key in out and out[key].get("status") in OK_STATUSES and r.get("status") not in OK_STATUSES:
            continue
        out[key] = r
    return out


def pending_jobs(articles: pd.DataFrame, n_runs: int, results_path: Path) -> list[tuple[dict, int]]:
    done = {k for k, r in latest_records(read_jsonl(results_path)).items() if r.get("status") in OK_STATUSES}
    rows = articles.to_dict("records")
    return [(a, k) for k in range(1, n_runs + 1) for a in rows if (a["article_id"], k) not in done]


def run_sync(task: Task, articles: pd.DataFrame, run_dir: Path, ocfg: dict, n_runs: int = 1, client=None) -> None:
    results_path = run_dir / "results.jsonl"
    jobs = pending_jobs(articles, n_runs, results_path)
    print(f"{len(jobs)} request(s) to send ({len(articles)} articles x {n_runs} run(s), already done skipped).")
    if not jobs:
        return
    system_prompt = build_system_prompt(task)
    rf = response_format(task)
    fp = prompt_fingerprint(task)
    lock = threading.Lock()
    counts: Counter = Counter()
    pending_api = []

    with results_path.open("a", encoding="utf-8") as fh:
        def write(rec: dict) -> None:
            with lock:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                counts[rec["status"]] += 1

        for a, k in jobs:
            rec = base_record(task, a["article_id"], k, ocfg, fp, "sync")
            pf = prefilter_record(task, a, rec)
            if pf:
                write(pf)
            else:
                pending_api.append((a, k))

        if pending_api and client is None:
            client = make_client(ocfg)

        def work(a: dict, k: int) -> dict:
            rec = base_record(task, a["article_id"], k, ocfg, fp, "sync")
            t0 = time.time()
            try:
                body = request_body(task, a, ocfg, system_prompt, rf)
                resp = client.chat.completions.create(**body)
                completion = resp.model_dump() if hasattr(resp, "model_dump") else dict(resp)
                parse_completion(task, rec, completion)
            except Exception as e:  # keep going; failed items are retried on the next run
                rec.update(status="api_error", error=f"{type(e).__name__}: {e}", output=None)
            rec["latency_s"] = round(time.time() - t0, 2)
            return rec

        total = len(pending_api)
        with ThreadPoolExecutor(max_workers=int(ocfg.get("max_workers", 4))) as pool:
            futs = [pool.submit(work, a, k) for a, k in pending_api]
            for i, fut in enumerate(as_completed(futs), 1):
                write(fut.result())
                if i % 10 == 0 or i == total:
                    print(f"  {i}/{total} done  {dict(counts)}", flush=True)
    print(f"Finished: {dict(counts)}")


# ---------------------------------------------------------------------------
# Batch API mode (50% cheaper, completes within 24h)
# ---------------------------------------------------------------------------

def batch_prepare(task: Task, articles: pd.DataFrame, run_dir: Path, ocfg: dict, n_runs: int = 1,
                  max_requests: int = 40000, max_bytes: int = 180_000_000) -> list[Path]:
    results_path = run_dir / "results.jsonl"
    jobs = pending_jobs(articles, n_runs, results_path)
    system_prompt = build_system_prompt(task)
    rf = response_format(task)
    fp = prompt_fingerprint(task)
    files: list[Path] = []
    fh = None
    n_in_file = size = 0
    n_prefiltered = 0
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    with results_path.open("a", encoding="utf-8") as res:
        for a, k in jobs:
            rec = base_record(task, a["article_id"], k, ocfg, fp, "batch")
            if prefilter_record(task, a, rec):
                res.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n_prefiltered += 1
                continue
            line = json.dumps(
                {
                    "custom_id": f"{a['article_id']}{SEP}{k}",
                    "method": "POST",
                    "url": "/v1/chat/completions",
                    "body": request_body(task, a, ocfg, system_prompt, rf),
                },
                ensure_ascii=False,
            ) + "\n"
            b = len(line.encode("utf-8"))
            if fh is None or n_in_file >= max_requests or size + b > max_bytes:
                if fh:
                    fh.close()
                p = run_dir / f"batch_input_{stamp}_{len(files) + 1:02d}.jsonl"
                files.append(p)
                fh = p.open("w", encoding="utf-8")
                n_in_file = size = 0
            fh.write(line)
            n_in_file += 1
            size += b
    if fh:
        fh.close()
    print(f"Prepared {len(jobs) - n_prefiltered} request(s) in {len(files)} file(s); {n_prefiltered} prefiltered.")
    return files


def _batch_log(run_dir: Path) -> list[dict]:
    p = run_dir / "batches.json"
    return json.loads(p.read_text()) if p.exists() else []


def _save_batch_log(run_dir: Path, log: list[dict]) -> None:
    (run_dir / "batches.json").write_text(json.dumps(log, indent=2))


def batch_submit(files: list[Path], run_dir: Path, ocfg: dict, client=None) -> None:
    client = client or make_client(ocfg)
    log = _batch_log(run_dir)
    for p in files:
        with p.open("rb") as f:
            up = client.files.create(file=f, purpose="batch")
        b = client.batches.create(input_file_id=up.id, endpoint="/v1/chat/completions", completion_window="24h",
                                  metadata={"run": run_dir.name, "file": p.name})
        log.append({"batch_id": b.id, "input_file": p.name, "input_file_id": up.id, "submitted": _now(), "collected": False})
        print(f"Submitted {p.name} -> {b.id}")
    _save_batch_log(run_dir, log)


def batch_status(run_dir: Path, ocfg: dict, client=None) -> list[dict]:
    client = client or make_client(ocfg)
    out = []
    for e in _batch_log(run_dir):
        b = client.batches.retrieve(e["batch_id"])
        rc = b.request_counts
        info = {"batch_id": b.id, "status": b.status, "completed": getattr(rc, "completed", None),
                "failed": getattr(rc, "failed", None), "total": getattr(rc, "total", None), "collected": e.get("collected")}
        print(info)
        out.append(info)
    return out


def batch_collect(task: Task, run_dir: Path, ocfg: dict, client=None) -> None:
    client = client or make_client(ocfg)
    log = _batch_log(run_dir)
    fp = prompt_fingerprint(task)
    counts: Counter = Counter()
    with (run_dir / "results.jsonl").open("a", encoding="utf-8") as res:
        for e in log:
            if e.get("collected"):
                continue
            b = client.batches.retrieve(e["batch_id"])
            if b.status not in ("completed", "expired", "cancelled", "failed"):
                print(f"{b.id}: still {b.status}; collect later.")
                continue
            lines = []
            for fid in (b.output_file_id, b.error_file_id):
                if fid:
                    lines += client.files.content(fid).text.splitlines()
            for line in lines:
                if not line.strip():
                    continue
                item = json.loads(line)
                aid, run = item["custom_id"].rsplit(SEP, 1)
                rec = base_record(task, aid, int(run), ocfg, fp, "batch")
                rec["batch_id"] = b.id
                resp = item.get("response") or {}
                if item.get("error") or resp.get("status_code", 200) != 200:
                    rec.update(status="api_error", output=None,
                               error=json.dumps(item.get("error") or resp.get("body"), ensure_ascii=False)[:2000])
                else:
                    parse_completion(task, rec, resp["body"])
                res.write(json.dumps(rec, ensure_ascii=False) + "\n")
                counts[rec["status"]] += 1
            e["collected"] = True
            e["status"] = b.status
            print(f"{b.id}: collected {len(lines)} result(s)")
    _save_batch_log(run_dir, log)
    print(f"Collected: {dict(counts)}. Failed items can be re-sent with `code` or a new `batch prepare`.")


# ---------------------------------------------------------------------------
# Run folder: manifest + flattened outputs
# ---------------------------------------------------------------------------

def _upstream_info(task: Task) -> Optional[dict]:
    from .upstream import load_manifest

    man = load_manifest(task)
    if not man:
        return None
    return {"source_repo": man.get("source_repo"), "source_git_head": man.get("source_git_head"),
            "snapshot_date": man.get("snapshot_date"), "upstream_prompt_version": man.get("upstream_prompt_version"),
            "files_sha256": {k: v["sha256"] for k, v in man["files"].items()}}


def init_run_dir(task: Task, run_dir: Path, ocfg: dict, force: bool = False) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    fp = prompt_fingerprint(task)
    man_p = run_dir / "run_manifest.json"
    if man_p.exists():
        man = json.loads(man_p.read_text())
        changed = [k for k, new in (("prompt_sha256", fp), ("model", ocfg.get("model"))) if man.get(k) != new]
        if changed and not force:
            raise SystemExit(
                f"Run folder {run_dir} was created with a different {', '.join(changed)}. "
                "Use a new --run-name (recommended) or --force to mix them."
            )
    man = {
        "task": task.name,
        "task_version": task.version,
        "codebook_version": task.codebook.get("version"),
        "prompt_sha256": fp,
        "upstream": _upstream_info(task),
        "model": ocfg.get("model"),
        "openai_config": {k: v for k, v in ocfg.items()},
        "created": _now(),
    }
    man_p.write_text(json.dumps(man, indent=2, ensure_ascii=False))
    (run_dir / "system_prompt.md").write_text(build_system_prompt(task), encoding="utf-8")
    (run_dir / "schema.json").write_text(json.dumps(build_schema(task), indent=2, ensure_ascii=False), encoding="utf-8")


def majority_vote(task: Task, wide_runs: list[pd.DataFrame]) -> pd.DataFrame:
    """Aggregate several runs: mode (single), >50% (multi categories), median (count)."""
    idx = sorted(set().union(*[set(w["article_id"]) for w in wide_runs]))
    frames = [w.set_index("article_id").reindex(idx) for w in wide_runs]
    out = pd.DataFrame(index=pd.Index(idx, name="article_id"))
    for v in task.variables:
        if v.type == "multi":
            for c in v.columns:
                m = pd.concat([f[c] for f in frames], axis=1)
                out[c] = np.where(m.notna().sum(axis=1) == 0, np.nan, (m.mean(axis=1, skipna=True) > 0.5).astype(float))
            out[v.id] = [
                "; ".join(l for l in v.labels if out.at[i, v.column(l)] == 1) if out.loc[i, v.columns].notna().any() else np.nan
                for i in idx
            ]
        elif v.type == "count":
            out[v.id] = pd.concat([f[v.id] for f in frames], axis=1).median(axis=1).round()
        elif v.type == "single":
            m = pd.concat([f[v.id] for f in frames], axis=1)
            vals, agree = [], []
            for _, row in m.iterrows():
                c = Counter(x for x in row if pd.notna(x))
                if not c:
                    vals.append(np.nan)
                    agree.append(np.nan)
                    continue
                top = c.most_common()
                # tie -> value of the earliest run among the tied labels
                best = [lbl for lbl, n in top if n == top[0][1]]
                vals.append(next(x for x in row if x in best))
                agree.append(top[0][1] / sum(c.values()))
            out[v.id] = vals
            out[f"{v.id}__run_agreement"] = agree
        else:
            out[v.id] = frames[0][v.id]
    return out.reset_index()


def finalize_run(task: Task, run_dir: Path, articles: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    recs = list(latest_records(read_jsonl(run_dir / "results.jsonl")).values())
    if not recs:
        print("No results yet.")
        return pd.DataFrame()
    # Re-run the (offline, deterministic) QC on the stored outputs so that
    # qc_findings.csv / summary.json follow the current qc.py. No API calls.
    texts = {}
    if articles is not None:
        texts = dict(zip(articles["article_id"], (articles["headline"].fillna("") + "\n" + articles["text"].fillna(""))))
    for r in recs:
        if r.get("status") in ("ok", "schema_error") and isinstance(r.get("output"), dict):
            r["qc"] = check_output(task, r["output"], expected_id=r["article_id"], article_text=texts.get(r["article_id"]))
    wide = records_to_wide(task, recs)
    runs = sorted(wide["run"].unique())
    meta = None
    if articles is not None:
        meta = articles.drop(columns=["text"]).copy()

    def with_meta(df: pd.DataFrame) -> pd.DataFrame:
        return df if meta is None else meta.merge(df, on="article_id", how="right")

    per_run = []
    for k in runs:
        w = wide[wide["run"] == k].sort_values("article_id")
        if len(runs) > 1:      # single run: coded.csv already holds it
            with_meta(w).to_csv(run_dir / f"coded_run{k}.csv", index=False, encoding="utf-8-sig")
        per_run.append(w)
    if len(runs) > 1:
        final = majority_vote(task, [w[w["status"].isin(OK_STATUSES)] for w in per_run])
        final.insert(1, "aggregation", f"majority_of_{len(runs)}_runs")
    else:
        final = per_run[0]
    with_meta(final).to_csv(run_dir / "coded.csv", index=False, encoding="utf-8-sig")

    # QC findings + summary
    qc_rows = [dict(article_id=r["article_id"], run=r.get("run", 1), **f) for r in recs for f in r.get("qc", [])]
    pd.DataFrame(qc_rows, columns=["article_id", "run", "severity", "check", "variable", "message"]).to_csv(
        run_dir / "qc_findings.csv", index=False, encoding="utf-8-sig")
    usage = pd.DataFrame([r.get("usage") or {} for r in recs])
    summary = {
        "n_records": len(recs),
        "status": dict(Counter(r.get("status") for r in recs)),
        "models_returned": dict(Counter(r.get("model") for r in recs if r.get("model"))),
        "prompt_sha256": sorted({r.get("prompt_sha256") for r in recs}),
        "tokens": {c: int(usage[c].fillna(0).sum()) for c in usage.columns} if len(usage.columns) else {},
        "qc": dict(Counter((f["severity"], f["check"]) for r in recs for f in r.get("qc", [])).most_common()) if qc_rows else {},
    }
    summary["qc"] = {f"{k[0]}:{k[1]}": n for k, n in summary["qc"].items()}
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    failed = [r for r in recs if r.get("status") not in OK_STATUSES]
    if failed:
        print(f"[warn] {len(failed)} item(s) not coded successfully; re-run the same command to retry them.")
    return final
