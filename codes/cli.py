"""Command-line interface:  python run.py <command> --help

    build-prompt   codebook -> system prompt + JSON schema (+ token/cost estimate)
    sample         new run_<N> folder: stratified sample (or all articles) + Excel sheets for human coders
    import-human   binary human-coding workbook -> run folder with ids.csv + one coding csv per coder
    code           code articles with the OpenAI API (sync, resumable)
    batch          same via the OpenAI Batch API: prepare | submit | status | collect
    finalize       rebuild coded.csv / summary from results.jsonl
    reliability    agreement between coders (human vs LLM, human vs human, run vs run)
    plot-reliability  (re)draw the figures of a reliability report
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

from . import llm
from .data import ID_ALIASES, is_question_sheet, load_articles, load_coding, read_ids
from .human import stratified_sample, write_template
from .prompt import (build_messages, build_schema, build_system_prompt, estimate_tokens, prompt_fingerprint,
                     render_codebook)
from .plots import plot_reliability
from .qc import check_output
from .reliability import compare, write_report
from .task import load_config, load_task, resolve_path


def _run_folder(task, name: str) -> Path:
    """runs/<task>/<name>/: samples/, prompts/ and analysis/ of one set of articles."""
    return task.run_dir.parent / name


def _copy_prompt(task, run_folder: Path):
    """Give a run folder its own copy of the task's prompt version (without build/ and LLM runs)."""
    dst = run_folder / "prompts" / task.version_label
    if not (dst / "task.yaml").exists():
        def skip(folder, names):
            return [n for n in names if n in ("build", ".DS_Store")
                    or any((Path(folder) / n / f).exists() for f in ("run_manifest.json", "results.jsonl"))]
        shutil.copytree(task.dir, dst, ignore=skip, dirs_exist_ok=True)
        print(f"Prompt {task.slug} copied to {dst}")
    return load_task(str(dst))


def _warn_if_prompt_changed(task) -> None:
    """The prompt (including the documents it reads from docs/) should still be the one that was built."""
    p = task.build_dir / "manifest.json"
    if p.exists() and json.loads(p.read_text(encoding="utf-8")).get("prompt_sha256") != prompt_fingerprint(task):
        print(f"[warn] The prompt changed since it was built: a prompt file or a document it reads from docs/ was edited.\n"
              f"       Check `git diff`; if intended, raise `version` in task.yaml and run "
              f"`python run.py build-prompt --task {task.slug} --force`.")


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
    elif not getattr(args, "all", False):
        p = task.samples_dir / "ids.csv"
        if not p.exists():
            sys.exit(f"No article list {p}; create it with `sample` or `import-human`, or pass --ids-file FILE or --all.")
        ids = read_ids(p)
    if ids is not None:
        missing = sorted(set(ids) - set(arts["article_id"]))
        if missing:
            print(f"[warn] {len(missing)} id(s) not found in data, e.g. {missing[:5]}")
        arts = arts.set_index("article_id").loc[[i for i in ids if i not in missing]].reset_index()
    if getattr(args, "limit", None):
        arts = arts.head(args.limit)
    return arts


# ---------------------------------------------------------------------------

def cmd_build_prompt(args, cfg):
    task = load_task(args.task)
    _warn_if_prompt_changed(task)
    fp = prompt_fingerprint(task)
    d = task.build_dir                                  # built once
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
    exclude = set()
    if not args.all:
        exclude = {str(e.get("article_id")) for e in task.examples}      # never validate on few-shot examples
        for prev in args.exclude_runs or []:
            exclude |= set(read_ids(_run_folder(task, prev) / "samples" / "ids.csv"))
    strata = args.strata or task.data_cfg.get("strata", [])
    s = arts if args.all else stratified_sample(arts, args.n, strata, seed=args.seed, exclude_ids=exclude)
    run = _run_folder(task, args.name or f"run_{len(s)}")
    d = run / "samples"
    if (d / "ids.csv").exists() and not args.force:
        sys.exit(f"Sample {d} exists; use another --name or --force.")
    d.mkdir(parents=True, exist_ok=True)
    s[["article_id"]].to_csv(d / "ids.csv", index=False)
    coders = [] if args.all else args.coders
    if not args.all:
        s.to_csv(d / "sample_articles.csv", index=False, encoding="utf-8-sig")
    for coder in coders:
        write_template(task, s, d / f"human_coding_{coder}.xlsx", coder)
    how = ("All articles in the data file." if args.all else
           f"Proportional stratified random sample by {' x '.join(strata) or 'nothing (simple random)'}, seed {args.seed}; "
           f"{len(exclude)} articles excluded beforehand (prompt examples"
           + (f" and the samples of {', '.join(args.exclude_runs)}" if args.exclude_runs else "") + ").")
    (d / "README.md").write_text(
        f"# {run.name}: where the {len(s)} articles come from\n\n"
        f"- **Population:** {len(arts):,} articles in `{args.data or task.data_cfg['path']}`\n- **Selection:** {how}\n"
        f"- **Drawn:** {dt.date.today().isoformat()} with `python run.py sample`\n- **Article list:** `ids.csv`\n", encoding="utf-8")
    new = _copy_prompt(task, run)
    alloc = s.groupby([c for c in strata if c in s.columns]).size() if strata else len(s)
    print(f"{len(s)} articles -> {d}\n{alloc}\nCode them:  python run.py code --task {new.slug} --run-name <model>")


def cmd_import_human(args, cfg):
    """Binary human-coding workbook (one sheet per coder) -> runs/<task>/<name>/samples/: ids.csv
    and human_<sheet>.csv, the coders for `reliability`."""
    task = load_task(args.task)
    book = resolve_path(args.workbook)
    xl = pd.ExcelFile(book)
    sheets = args.sheets or [s for s in xl.sheet_names if is_question_sheet(pd.read_excel(xl, sheet_name=s, nrows=0))]
    if not sheets:
        sys.exit(f"{book.name}: no coder sheet (Global_ID + 'Qn Variable | Category' columns) found")
    d = _run_folder(task, args.name) / "samples"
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
    task = _copy_prompt(task, d.parent)
    s0 = sheets[0]
    print(f"Code them:     python run.py code --task {task.slug} --run-name <model>")
    print(f"Reliability:   python run.py reliability --task {task.slug} --coder {s0}={d.relative_to(resolve_path('.'))}/human_{s0}.csv "
          f"--coder llm={task.runs_dir.relative_to(resolve_path('.'))}/<model> --reference {s0}")


def cmd_code(args, cfg):
    task = load_task(args.task)
    _warn_if_prompt_changed(task)
    ocfg = _ocfg(cfg, args)
    arts = _select(task, args, cfg)
    run_dir = task.runs_dir / args.run_name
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
    run_dir = task.runs_dir / args.run_name
    if args.action == "prepare":
        arts = _select(task, args, cfg)
        llm.init_run_dir(task, run_dir, ocfg, force=args.force)
        files = llm.batch_prepare(task, arts, run_dir, ocfg, n_runs=args.runs)
        if args.submit and files:
            llm.batch_submit(files, run_dir, ocfg)
        elif files:
            print("Inspect the file(s), then:  python run.py batch submit --task", task.slug, "--run-name", args.run_name)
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
    llm.finalize_run(task, task.runs_dir / args.run_name, load_articles(task, args.data))


def _report_dir(task, name) -> Path:
    """analysis/reliability_<version>/, or reliability_<version>_<name>/ for an extra comparison."""
    return task.analysis_dir / (f"reliability_{task.version_label}" + (f"_{name}" if name else ""))


def cmd_reliability(args, cfg):
    task = load_task(args.task)
    vcfg = cfg.get("reliability", {})
    coders, problems = {}, []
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
    d = _report_dir(task, args.name)
    if d.exists() and any(d.iterdir()) and not args.force:
        sys.exit(f"{d} exists; pass --force to overwrite it or --name LABEL for {d.name}_LABEL/.")
    meta = {"generated": dt.datetime.now().isoformat(timespec="seconds"), "task": task.slug,
            "coders": ", ".join(coders), "reference": args.reference, "thresholds": str(th), "n_boot": n_boot}
    xlsx = write_report(res, d, meta, problems)
    try:
        figs = plot_reliability(task, d, th, title=task.run_dir.name)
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


def cmd_plot_reliability(args, cfg):
    task = load_task(args.task)
    d = _report_dir(task, args.name)
    if not (d / "variable_summary.csv").exists():
        sys.exit(f"No reliability report in {d}")
    vcfg = cfg.get("reliability", {})
    th = {"acceptable": vcfg.get("acceptable", 0.8), "tentative": vcfg.get("tentative", 0.667)}
    for f in plot_reliability(task, d, th, title=task.run_dir.name):
        print(f"-> {f}")


# ---------------------------------------------------------------------------

def main(argv=None):
    p = argparse.ArgumentParser(prog="run.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", help="config file (default: config.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, data=True):
        sp.add_argument("--task", required=True, help="<task>/run_<N>/<version>, e.g. news_selection/run_450/v2 (a shorter name works when it fits only one)")
        if data:
            sp.add_argument("--data", help="override the data file in task.yaml")

    def selection(sp):
        g = sp.add_mutually_exclusive_group()
        g.add_argument("--ids-file", help="csv/xlsx with an article_id column (default: samples/ids.csv of the run folder)")
        g.add_argument("--all", action="store_true", help="all articles in the data file")
        sp.add_argument("--limit", type=int, help="only the first N selected articles (for testing)")
        sp.add_argument("--runs", type=int, default=1, help="independent runs per article (stability check)")
        sp.add_argument("--model", help="override openai.model in config.yaml")
        sp.add_argument("--force", action="store_true", help="allow a run folder created with another prompt/model")

    sp = sub.add_parser("build-prompt", help="render prompt + schema from the codebook")
    common(sp)
    sp.add_argument("--article-id", help="article used for example_messages.json")
    sp.add_argument("--force", action="store_true", help="rebuild even if the prompt folder exists")
    sp.set_defaults(func=cmd_build_prompt)

    sp = sub.add_parser("sample", help="new run folder: stratified sample (or all articles) + human coding sheets")
    common(sp)
    g = sp.add_mutually_exclusive_group(required=True)
    g.add_argument("--n", type=int, help="number of articles to draw")
    g.add_argument("--all", action="store_true", help="every article in the data file (full-scale coding; no human sheets)")
    sp.add_argument("--name", help="run folder under runs/<task>/ (default run_<N>); it gets a copy of the --task prompt")
    sp.add_argument("--seed", type=int, default=2026)
    sp.add_argument("--strata", nargs="*", help="override stratification columns")
    sp.add_argument("--coders", nargs="*", default=["coder1", "coder2"], help="one Excel sheet per coder")
    sp.add_argument("--exclude-runs", nargs="*", help="earlier run folders, e.g. run_60, whose articles must not be drawn again")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_sample)

    sp = sub.add_parser("import-human", help="binary human-coding workbook -> sample + per-coder csv")
    common(sp)
    sp.add_argument("--workbook", required=True, help="e.g. docs/content_coding/Extreme_Weather_Human_Coding_230_Binary.xlsx")
    sp.add_argument("--name", required=True, help="run folder under runs/<task>/, e.g. run_230; it gets a copy of the --task prompt")
    sp.add_argument("--sheets", nargs="*", help="coder sheets (default: every sheet with Q columns)")
    sp.add_argument("--phases", nargs="*", help="keep only these Phase values, e.g. Pilot Development")
    sp.add_argument("--force", action="store_true")
    sp.set_defaults(func=cmd_import_human)

    sp = sub.add_parser("code", help="code articles via the OpenAI API (resumable)")
    common(sp)
    selection(sp)
    sp.add_argument("--run-name", required=True, help="folder of this LLM run inside the prompt version folder, by convention the model, e.g. gpt6_1_terra")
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

    sp = sub.add_parser("reliability", aliases=["validate"], help="agreement between two or more coders")
    common(sp)
    sp.add_argument("--coder", action="append", required=True,
                    help="NAME=PATH (human .xlsx or book.xlsx#SHEET, LLM coded.csv, run folder, or results.jsonl; "
                         "append @runK to a run folder for a single run). Repeat for each coder.")
    sp.add_argument("--reference", help="coder treated as ground truth for precision/recall (usually the human)")
    sp.add_argument("--name", help="extra comparison: write analysis/reliability_<version>_<name>/ instead of analysis/reliability_<version>/")
    sp.add_argument("--force", action="store_true", help="overwrite an existing report folder")
    sp.add_argument("--bootstrap", type=int, help="bootstrap resamples for CIs (0 = off)")
    sp.add_argument("--common-only", action="store_true", help="only articles coded by every coder")
    sp.set_defaults(func=cmd_reliability)

    sp = sub.add_parser("plot-reliability", aliases=["plot-validation"], help="(re)draw the figures of a reliability report")
    common(sp, data=False)
    sp.add_argument("--name", help="for a reliability_<version>_<name>/ report")
    sp.set_defaults(func=cmd_plot_reliability)

    args = p.parse_args(argv)
    cfg = load_config(args.config)
    args.func(args, cfg)


if __name__ == "__main__":
    main()
