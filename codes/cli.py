"""Command-line interface:  python run.py <command> --help

    check-upstream compare sources/ snapshots with climate-media-llm-coding
    build-prompt   codebook -> system prompt + JSON schema (+ token/cost estimate)
    sample         stratified validation sample + Excel sheets for human coders
    import-human   binary human-coding workbook -> sample (ids.csv) + one coding csv per coder
    code           code articles with the OpenAI API (sync, resumable)
    batch          same via the OpenAI Batch API: prepare | submit | status | collect
    finalize       rebuild coded.csv / summary from results.jsonl
    validate       reliability between coders (human vs LLM, human vs human, run vs run)
    plot-validation  (re)draw the figures of a validate report
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

from . import llm, upstream
from .data import ID_ALIASES, is_question_sheet, load_articles, load_coding, read_ids
from .human import stratified_sample, write_template
from .prompt import (build_messages, build_schema, build_system_prompt, estimate_tokens, prompt_fingerprint,
                     render_codebook)
from .plots import plot_validation
from .qc import check_output
from .reliability import compare, write_report
from .task import load_config, load_task, resolve_path


def _dir(task, kind: str) -> Path:
    """Output folder of the task: <task>/runs. Everything about one set of articles lives in
    runs/<sample>/: the sample itself in sample/, the LLM runs in <version>_<model>/, and the
    validate reports in validation/."""
    return task.out_dir(kind)


def _sample_dir(task, name: str) -> Path:
    """<task>/runs/<name>/sample/: ids.csv + human coding sheets of a sample."""
    return _dir(task, "runs") / name / "sample"


def _ocfg(cfg: dict, args) -> dict:
    o = dict(cfg.get("openai", {}))
    if getattr(args, "model", None):
        o["model"] = args.model
    if getattr(args, "workers", None):
        o["max_workers"] = args.workers
    return o


def _select(task, args, cfg) -> pd.DataFrame:
    arts = load_articles(task, getattr(args, "data", None))
    ids = None
    if getattr(args, "ids_file", None):
        ids = read_ids(args.ids_file)
    elif getattr(args, "sample", None):
        ids = read_ids(_sample_dir(task, args.sample) / "ids.csv")
    if ids is not None:
        missing = sorted(set(ids) - set(arts["article_id"]))
        if missing:
            print(f"[warn] {len(missing)} id(s) not found in data, e.g. {missing[:5]}")
        arts = arts.set_index("article_id").loc[[i for i in ids if i not in missing]].reset_index()
    elif not getattr(args, "all", False):
        sys.exit("Choose the articles: --sample NAME, --ids-file FILE, or --all")
    if getattr(args, "limit", None):
        arts = arts.head(args.limit)
    return arts


# ---------------------------------------------------------------------------

def cmd_check_upstream(args, cfg):
    task = load_task(args.task)
    man = upstream.load_manifest(task)
    if not man:
        sys.exit(f"Task {task.slug} has no sources/UPSTREAM.yaml")
    if args.update:
        changed = upstream.update(task)
        print(f"Updated {len(changed)} snapshot(s): {changed or 'none'}")
        if changed:
            print("Bump `version` in task.yaml, then run build-prompt (codebook.yaml is re-checked on load).")
            load_task(args.task)
        return
    rows = upstream.check(task)
    print(f"Source: {upstream.source_root(man)}  (snapshot {man.get('snapshot_date')}, "
          f"upstream prompt_version {man.get('upstream_prompt_version')})")
    for r in rows:
        print(f"  {r['status']:<17} {r['file']}")
    if any(r["status"] == "upstream_changed" for r in rows):
        print("Upstream changed: review the diff, then `check-upstream --update`.")
    if any(r["status"] == "local_edit" for r in rows):
        print("Snapshots were edited locally: make the change upstream instead, or re-sync with --update.")


def cmd_build_prompt(args, cfg):
    task = load_task(args.task)
    upstream.warn_if_drift(task)
    fp = prompt_fingerprint(task)
    d = task.build_dir                                  # <task>/prompts/<version>/build/, built once
    if d.exists() and not args.force:
        print(f"Prompt folder {d} exists; skipping (use --force to rebuild).")
        return
    d.mkdir(parents=True, exist_ok=True)
    system = build_system_prompt(task)
    (d / "system_prompt.md").write_text(system, encoding="utf-8")
    (d / "schema.json").write_text(json.dumps(build_schema(task), indent=2, ensure_ascii=False), encoding="utf-8")
    # Only when the codebook is generated from codebook.yaml; a verbatim codebook_text
    # is already inside system_prompt.md, and a rendered copy would not be what is sent.
    if task.render_codebook and not task.codebook_text:
        (d / "codebook_rendered.md").write_text(render_codebook(task), encoding="utf-8")

    # validate few-shot examples against the schema
    for ex in task.examples:
        bad = [f for f in check_output(task, ex["output"], ex.get("article_id")) if f["severity"] == "error"]
        if bad:
            print(f"[error] example {ex.get('article_id')}: {bad}")

    arts = load_articles(task, args.data)
    example = arts[arts["article_id"] == args.article_id].iloc[0].to_dict() if args.article_id else arts.iloc[0].to_dict()
    msgs = build_messages(task, example, system)
    (d / "example_messages.json").write_text(json.dumps(msgs, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    sys_tok = estimate_tokens(system) + sum(estimate_tokens(m["content"]) for m in msgs[1:-1])
    art_tok = arts["text"].map(estimate_tokens) + arts["headline"].map(estimate_tokens)
    out_tok = 900 if task.include_rationale else 250
    manifest = {
        "task": task.name, "task_version": task.version, "codebook_version": task.codebook.get("version"),
        "prompt_sha256": fp, "created": dt.datetime.now().isoformat(timespec="seconds"),
        "upstream": {k: (upstream.load_manifest(task) or {}).get(k) for k in ("source_git_head", "snapshot_date", "upstream_prompt_version")},
        "n_articles": len(arts),
        "tokens_estimate": {
            "static_prefix_per_request": sys_tok,
            "article_mean": round(float(art_tok.mean()), 1),
            "article_max": int(art_tok.max()),
            "input_total_all_articles": int(sys_tok * len(arts) + art_tok.sum()),
            "output_per_request_rough": out_tok,
        },
    }
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"\nPrompt files written to {d}")


def cmd_sample(args, cfg):
    task = load_task(args.task)
    arts = load_articles(task, args.data)
    exclude = {str(e.get("article_id")) for e in task.examples}      # never validate on few-shot examples
    for prev in args.exclude_samples or []:
        exclude |= set(read_ids(_sample_dir(task, prev) / "ids.csv"))
    d = _sample_dir(task, args.name)
    if (d / "ids.csv").exists() and not args.force:
        sys.exit(f"Sample {d} exists; use another --name or --force.")
    strata = args.strata or task.data_cfg.get("strata", [])
    s = stratified_sample(arts, args.n, strata, seed=args.seed, exclude_ids=exclude)
    d.mkdir(parents=True, exist_ok=True)
    s[["article_id"]].to_csv(d / "ids.csv", index=False)
    s.to_csv(d / "sample_articles.csv", index=False, encoding="utf-8-sig")
    for coder in args.coders:
        write_template(task, s, d / f"human_coding_{coder}.xlsx", coder)
    alloc = s.groupby([c for c in strata if c in s.columns]).size() if strata else len(s)
    print(f"Sampled {len(s)} articles (seed {args.seed}, excluded {len(exclude)}) -> {d}\n{alloc}")


def cmd_import_human(args, cfg):
    """Binary human-coding workbook (one sheet per coder) -> runs/<name>/sample/ for `code --sample`
    and `validate --coder NAME=<task>/runs/<name>/sample/human_<sheet>.csv`."""
    task = load_task(args.task)
    book = resolve_path(args.workbook)
    xl = pd.ExcelFile(book)
    sheets = args.sheets or [s for s in xl.sheet_names if is_question_sheet(pd.read_excel(xl, sheet_name=s, nrows=0))]
    if not sheets:
        sys.exit(f"{book.name}: no coder sheet (Global_ID + 'Qn Variable | Category' columns) found")
    d = _sample_dir(task, args.name)
    if (d / "ids.csv").exists() and not args.force:
        sys.exit(f"Sample {d} exists; use another --name or --force.")
    arts = load_articles(task, args.data).set_index("article_id")
    coded: dict[str, pd.DataFrame] = {}
    for s in sheets:
        raw = pd.read_excel(xl, sheet_name=s)
        df, probs = load_coding(task, Path(f"{book}#{s}"))
        if "Phase" in raw.columns:
            id_col = next(c for c in ID_ALIASES if c in raw.columns)
            phase = dict(zip(raw[id_col].astype(str).str.strip(), raw["Phase"]))
            df.insert(0, "phase", df.index.map(phase))
            if args.phases:
                df = df[df["phase"].isin(args.phases)]
        coded[s] = df
        print(f"{s}: {len(df)} coded article(s)")
        for msg in probs:
            print(f"  [warn] {msg}")
    ids = sorted(set().union(*[set(df.index) for df in coded.values()]))
    missing = [i for i in ids if i not in arts.index]
    if missing:
        print(f"[warn] {len(missing)} coded id(s) not in the task data, e.g. {missing[:5]}")
    examples = {str(e.get("article_id")) for e in task.examples}
    if examples & set(ids):
        print(f"[warn] few-shot example article(s) in the human sample: {sorted(examples & set(ids))}")
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"article_id": ids}).to_csv(d / "ids.csv", index=False)
    for s, df in coded.items():
        if len(df):                                    # a coder who has not started gets no file
            df.reset_index().to_csv(d / f"human_{s}.csv", index=False, encoding="utf-8-sig")
    sheets = [s for s in sheets if len(coded[s])] or sheets
    (d / "source.json").write_text(json.dumps({
        "workbook": str(args.workbook), "sheets": sheets, "phases": args.phases,
        "n_articles": len(ids), "per_sheet": {s: len(df) for s, df in coded.items()},
        "created": dt.datetime.now().isoformat(timespec="seconds")}, indent=2, ensure_ascii=False))
    print(f"\n{len(ids)} article id(s) -> {d / 'ids.csv'}")
    print(f"Code them:     python run.py code --task {task.slug} --sample {args.name} --run-name {args.name}/v{task.version}_<model>")
    s0 = sheets[0]
    print(f"Then validate: python run.py validate --task {task.slug} --coder {s0}={d.relative_to(resolve_path('.'))}/human_{s0}.csv "
          f"--coder llm={task.family_dir.name}/runs/{args.name}/v{task.version}_<model> --reference {s0}")


def cmd_code(args, cfg):
    task = load_task(args.task)
    upstream.warn_if_drift(task)
    ocfg = _ocfg(cfg, args)
    arts = _select(task, args, cfg)
    run_dir = _dir(task, "runs") / args.run_name
    if args.dry_run:
        msgs = build_messages(task, arts.iloc[0].to_dict())
        body = llm.request_body(task, arts.iloc[0].to_dict(), ocfg, msgs[0]["content"], {"type": "json_schema", "...": "..."})
        body["messages"] = [{"role": m["role"], "content": m["content"][:300] + ("…" if len(m["content"]) > 300 else "")} for m in body["messages"]]
        print(json.dumps(body, indent=2, ensure_ascii=False, default=str))
        print(f"\nDry run: {len(arts)} article(s) x {args.runs} run(s) would be sent to {ocfg['model']}.")
        return
    llm.init_run_dir(task, run_dir, ocfg, force=args.force)
    llm.run_sync(task, arts, run_dir, ocfg, n_runs=args.runs)
    llm.finalize_run(task, run_dir, load_articles(task, args.data))
    print(f"\nOutputs in {run_dir}")


def cmd_batch(args, cfg):
    task = load_task(args.task)
    ocfg = _ocfg(cfg, args)
    run_dir = _dir(task, "runs") / args.run_name
    if args.action == "prepare":
        arts = _select(task, args, cfg)
        llm.init_run_dir(task, run_dir, ocfg, force=args.force)
        files = llm.batch_prepare(task, arts, run_dir, ocfg, n_runs=args.runs)
        if args.submit and files:
            llm.batch_submit(files, run_dir, ocfg)
        elif files:
            print("Inspect the file(s), then:  python run.py batch submit --task", task.name, "--run-name", args.run_name)
    elif args.action == "submit":
        log = {e["input_file"] for e in llm._batch_log(run_dir)}
        files = sorted(p for p in run_dir.glob("batch_input_*.jsonl") if p.name not in log)
        if not files:
            sys.exit("Nothing to submit (run `batch prepare` first).")
        llm.batch_submit(files, run_dir, ocfg)
    elif args.action == "status":
        llm.batch_status(run_dir, ocfg)
    elif args.action == "collect":
        llm.batch_collect(task, run_dir, ocfg)
        llm.finalize_run(task, run_dir, load_articles(task, args.data))


def cmd_finalize(args, cfg):
    task = load_task(args.task)
    llm.finalize_run(task, _dir(task, "runs") / args.run_name, load_articles(task, args.data))


def _infer_run_group(task, paths: list[Path]) -> str | None:
    """Run group shared by the LLM coders: <task>/runs/<group>/<run>/coded.csv -> <group>."""
    runs = _dir(task, "runs").resolve()
    found = set()
    for p in paths:
        try:
            rel = Path(str(p).split("#")[0]).resolve().relative_to(runs)
        except ValueError:
            continue
        if len(rel.parts) >= 3:
            found.add(rel.parts[0])
    return found.pop() if len(found) == 1 else None


def cmd_validate(args, cfg):
    task = load_task(args.task)
    vcfg = cfg.get("validation", {})
    coders, problems, paths = {}, [], []
    for spec in args.coder:
        if "=" not in spec:
            sys.exit(f"--coder must be NAME=PATH, got {spec!r}")
        name, path = spec.split("=", 1)
        run = None
        if "@run" in path:
            path, run = path.split("@run")
            run = int(run)
        p = resolve_path(path)
        if p.is_dir():
            p = p / ("results.jsonl" if run else "coded.csv")
        df, probs = load_coding(task, p, run=run)
        coders[name] = df
        paths.append(p)
        problems += probs
        print(f"{name}: {len(df)} articles from {p}")
    if len(coders) < 2:
        sys.exit("Need at least two --coder entries.")
    if args.common_only:
        common = set.intersection(*[set(d.index) for d in coders.values()])
        coders = {k: d.loc[sorted(common)] for k, d in coders.items()}
        print(f"Restricted to {len(common)} articles coded by everyone.")
    try:
        arts = load_articles(task, args.data)
    except Exception:
        arts = None
    th = {"acceptable": vcfg.get("acceptable", 0.8), "tentative": vcfg.get("tentative", 0.667)}
    n_boot = args.bootstrap if args.bootstrap is not None else vcfg.get("bootstrap", 1000)
    res = compare(task, coders, reference=args.reference, articles=arts, n_boot=n_boot,
                  seed=vcfg.get("seed", 42), thresholds=th)
    group = args.run_group or _infer_run_group(task, paths)
    if not group:
        sys.exit("Cannot tell which run group these coders belong to; pass --run-group NAME "
                 "(the report goes to <task>/runs/NAME/validation/).")
    d = _dir(task, "runs") / group / ("validation" + (f"_{args.name}" if args.name else ""))
    if d.exists() and any(d.iterdir()) and not args.force:
        sys.exit(f"{d} exists; pass --force to overwrite it or --name LABEL for {d.name}_LABEL/.")
    meta = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "task": task.slug,
            "coders": ", ".join(coders), "reference": args.reference, "thresholds": str(th), "n_boot": n_boot}
    xlsx = write_report(res, d, meta, problems)
    try:
        figs = plot_validation(task, d, th)
    except Exception as e:                      # figures are a convenience; never lose the report
        figs = []
        print(f"[warn] figures not drawn: {e}")
    if problems:
        print(f"[warn] {len(problems)} input problem(s), e.g.:\n  " + "\n  ".join(problems[:10]))
    cols = [c for c in ["pair", "variable", "n", "kripp_alpha", "cohen_kappa", "gwet_ac1", "percent_agreement", "verdict"]
            if c in res["variable_summary"]]
    with pd.option_context("display.width", 200, "display.max_rows", 200, "display.float_format", "{:.3f}".format):
        print(res["variable_summary"][cols].to_string(index=False))
    print(f"\nReport: {xlsx}\n        {d / 'summary.md'}")
    for f in figs:
        print(f"        {f}")


def cmd_plot_validation(args, cfg):
    task = load_task(args.task)
    d = _dir(task, "runs") / args.run_group / ("validation" + (f"_{args.name}" if args.name else ""))
    if not (d / "variable_summary.csv").exists():
        sys.exit(f"No validate report in {d}")
    vcfg = cfg.get("validation", {})
    th = {"acceptable": vcfg.get("acceptable", 0.8), "tentative": vcfg.get("tentative", 0.667)}
    for f in plot_validation(task, d, th):
        print(f"-> {f}")


# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(prog="run.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", help="config file (default: config.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, data=True):
        sp.add_argument("--task", default="content_coding", help="<task>/<version>, e.g. news_selection/v2 (a bare name works when the task has one version; default content_coding)")
        if data:
            sp.add_argument("--data", help="override the data file in task.yaml")

    def selection(sp):
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--sample", help="name of a sample (reads <task>/runs/NAME/sample/ids.csv)")
        g.add_argument("--ids-file", help="csv/xlsx with an article_id column")
        g.add_argument("--all", action="store_true", help="all articles in the data file")
        sp.add_argument("--limit", type=int, help="only the first N selected articles (for testing)")
        sp.add_argument("--runs", type=int, default=1, help="independent runs per article (stability check)")
        sp.add_argument("--model", help="override openai.model in config.yaml")
        sp.add_argument("--force", action="store_true", help="allow a run folder created with another prompt/model")

    sp = sub.add_parser("check-upstream", help="compare sources/ snapshots with climate-media-llm-coding")
    common(sp, data=False)
    sp.add_argument("--update", action="store_true", help="copy current upstream files over the snapshots")
    sp.set_defaults(func=cmd_check_upstream)

    sp = sub.add_parser("build-prompt", help="render prompt + schema from the codebook")
    common(sp)
    sp.add_argument("--article-id", help="article used for example_messages.json")
    sp.add_argument("--force", action="store_true", help="rebuild even if the prompt folder exists")
    sp.set_defaults(func=cmd_build_prompt)

    sp = sub.add_parser("sample", help="stratified validation sample + human coding sheets")
    common(sp)
    sp.add_argument("--name", required=True, help="sample name, e.g. pilot or test (written to <task>/runs/NAME/sample/)")
    sp.add_argument("--n", type=int, required=True)
    sp.add_argument("--seed", type=int, default=2026)
    sp.add_argument("--strata", nargs="*", help="override stratification columns")
    sp.add_argument("--coders", nargs="*", default=["coder1", "coder2"], help="one Excel sheet per coder")
    sp.add_argument("--exclude-samples", nargs="*", help="earlier samples whose articles must not be drawn again")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_sample)

    sp = sub.add_parser("import-human", help="binary human-coding workbook -> sample + per-coder csv")
    common(sp)
    sp.add_argument("--workbook", required=True, help="e.g. docs/Extreme_Weather_Human_Coding_230_Binary.xlsx")
    sp.add_argument("--name", required=True, help="sample name, e.g. human230 (written to <task>/runs/NAME/sample/)")
    sp.add_argument("--sheets", nargs="*", help="coder sheets (default: every sheet with Q columns)")
    sp.add_argument("--phases", nargs="*", help="keep only these Phase values, e.g. Pilot Development")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_import_human)

    sp = sub.add_parser("code", help="code articles via the OpenAI API (resumable)")
    common(sp)
    selection(sp)
    sp.add_argument("--run-name", required=True, help="output folder under <task>/runs/, by convention <sample>/<version>_<model>, e.g. pilot_450/v2_gpt6_1_terra")
    sp.add_argument("--workers", type=int, help="parallel requests")
    sp.add_argument("--dry-run", action="store_true", help="show the request, send nothing")
    sp.set_defaults(func=cmd_code)

    sp = sub.add_parser("batch", help="OpenAI Batch API (50%% cheaper, <=24h)")
    sp.add_argument("action", choices=["prepare", "submit", "status", "collect"])
    common(sp)
    selection(sp)
    sp.add_argument("--run-name", required=True)
    sp.add_argument("--submit", action="store_true", help="with prepare: submit immediately")
    sp.set_defaults(func=cmd_batch)

    sp = sub.add_parser("finalize", help="rebuild coded.csv and summary.json from results.jsonl")
    common(sp)
    sp.add_argument("--run-name", required=True)
    sp.set_defaults(func=cmd_finalize)

    sp = sub.add_parser("validate", help="reliability between two or more coders")
    common(sp)
    sp.add_argument("--coder", action="append", required=True,
                    help="NAME=PATH (human .xlsx or book.xlsx#SHEET, LLM coded.csv, run folder, or results.jsonl; "
                         "append @runK to a run folder for a single run). Repeat for each coder.")
    sp.add_argument("--reference", help="coder treated as ground truth for precision/recall (usually the human)")
    sp.add_argument("--run-group", help="folder under <task>/runs/ holding the compared runs (default: inferred "
                                        "from the LLM coder paths); the report goes to <task>/runs/<group>/validation/")
    sp.add_argument("--name", help="extra comparison in the same group: write validation_<name>/ instead")
    sp.add_argument("--force", action="store_true", help="overwrite an existing report folder")
    sp.add_argument("--bootstrap", type=int, help="bootstrap resamples for CIs (0 = off)")
    sp.add_argument("--common-only", action="store_true", help="only articles coded by every coder")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("plot-validation", help="(re)draw the figures of a validate report")
    common(sp, data=False)
    sp.add_argument("--run-group", required=True, help="folder under <task>/runs/, e.g. human230")
    sp.add_argument("--name", help="for a validation_<name>/ report")
    sp.set_defaults(func=cmd_plot_validation)

    args = p.parse_args(argv)
    cfg = load_config(args.config)
    args.func(args, cfg)


if __name__ == "__main__":
    main()
