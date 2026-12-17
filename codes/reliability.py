"""Compare coders (human vs LLM, human vs human, LLM run vs run) and write a
reliability report.

Primary index per variable (see thresholds in config.yaml):
    single-response  Krippendorff's alpha (nominal) + Cohen's kappa
    multi-response   pooled Krippendorff's alpha over all article x category
                     0/1 decisions + mean per-category Cohen's kappa
    count            Krippendorff's alpha (ratio by default) + ICC(2,1)
"""

from __future__ import annotations

import itertools
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from . import metrics as M
from .data import multi_labels
from .task import Task, Variable


def verdict(x: float, th: dict) -> str:
    if x is None or np.isnan(x):
        return "n/a"
    if x >= th.get("acceptable", 0.8):
        return "acceptable"
    if x >= th.get("tentative", 0.667):
        return "tentative"
    return "revise"


def _pairs(names: list[str], reference: Optional[str]) -> list[tuple[str, str]]:
    if reference:
        others = [n for n in names if n != reference]
        return [(reference, o) for o in others] + list(itertools.combinations(others, 2))
    return list(itertools.combinations(names, 2))


def _fmt(v: Variable, row: pd.Series):
    if v.type == "multi":
        labs = multi_labels(v, row)
        return None if labs is None else "; ".join(labs) if labs else "(none)"
    x = row.get(v.id)
    return None if pd.isna(x) else x


def _binary(df: pd.DataFrame, col: str, ids) -> np.ndarray:
    return pd.to_numeric(df.loc[ids, col], errors="coerce").astype(float).values


def compare(
    task: Task,
    coders: dict[str, pd.DataFrame],
    reference: Optional[str] = None,
    articles: Optional[pd.DataFrame] = None,
    n_boot: int = 1000,
    seed: int = 42,
    thresholds: Optional[dict] = None,
) -> dict[str, pd.DataFrame]:
    th = thresholds or {"acceptable": 0.8, "tentative": 0.667}
    names = list(coders)
    if reference and reference not in coders:
        raise ValueError(f"reference {reference!r} is not one of {names}")
    headline = {}
    if articles is not None:
        headline = dict(zip(articles["article_id"], articles["headline"]))

    var_rows, cat_rows, conf_rows, dis_rows = [], [], [], []

    for A, B in _pairs(names, reference):
        da, db = coders[A], coders[B]
        ids = da.index.intersection(db.index)
        pair = f"{A} vs {B}"
        for v in task.coded_variables:
            row = {"pair": pair, "coder_a": A, "coder_b": B, "variable": v.id, "type": v.type}

            if v.type == "single":
                a, b = da.loc[ids, v.id].values, db.loc[ids, v.id].values
                pa_, pb_ = M.paired(a, b)
                row.update(
                    n=len(pa_),
                    percent_agreement=M.percent_agreement(a, b),
                    cohen_kappa=M.cohen_kappa(a, b),
                    kripp_alpha=M.kripp_pair(a, b, "nominal"),
                    gwet_ac1=M.gwet_ac1(a, b, categories=v.labels),
                )
                row["kappa_ci"] = M.bootstrap_ci(M.cohen_kappa, a, b, n_boot, seed)
                row["alpha_ci"] = M.bootstrap_idx(lambda i: M.kripp_pair(pa_[i], pb_[i]), len(pa_), n_boot, seed)
                # Cronbach's alpha on one-vs-rest 0/1 indicators (labels are nominal)
                oa = (pa_[:, None] == np.array(v.labels, dtype=object)[None, :]).astype(float)
                ob = (pb_[:, None] == np.array(v.labels, dtype=object)[None, :]).astype(float)
                row["cronbach_alpha"] = M.cronbach_alpha(oa, ob)
                row["cronbach_ci"] = M.bootstrap_idx(lambda i, oa=oa, ob=ob: M.cronbach_alpha(oa[i], ob[i]), len(pa_), n_boot, seed)
                # one-vs-rest per category
                for lbl in v.labels:
                    ba, bb = (pa_ == lbl).astype(float), (pb_ == lbl).astype(float)
                    cat_rows.append(_cat_row(pair, v, lbl, ba, bb))
                cm = M.confusion(a, b, v.labels)
                cm.index = [f"{A}: {i}" for i in cm.index]
                for idx, r in cm.iterrows():
                    conf_rows.append({"pair": pair, "variable": v.id, "row (coder_a)": idx, **{f"{B}: {c}": n for c, n in r.items()}})
                conf_rows.append({})

            elif v.type == "multi":
                # keep articles that both coders coded for this variable
                ok = [i for i in ids if da.loc[i, v.columns].notna().any() and db.loc[i, v.columns].notna().any()]
                A_mat = np.column_stack([_binary(da, c, ok) for c in v.columns]) if ok else np.zeros((0, len(v.columns)))
                B_mat = np.column_stack([_binary(db, c, ok) for c in v.columns]) if ok else np.zeros((0, len(v.columns)))
                kappas: list[float] = []
                tp = fp = fn = 0.0
                f1s = []
                for j, lbl in enumerate(v.labels):
                    cr = _cat_row(pair, v, lbl, A_mat[:, j], B_mat[:, j])
                    cat_rows.append(cr)
                    if not np.isnan(cr["cohen_kappa"]):
                        kappas.append(cr["cohen_kappa"])
                    tp += cr["tp"]; fp += cr["fp"]; fn += cr["fn"]
                    if cr["prevalence_a"] > 0:
                        f1s.append(cr["f1"])
                micro_p = tp / (tp + fp) if tp + fp else np.nan
                micro_r = tp / (tp + fn) if tp + fn else np.nan
                sets_a = [set(np.array(v.labels)[A_mat[i] == 1]) for i in range(len(ok))]
                sets_b = [set(np.array(v.labels)[B_mat[i] == 1]) for i in range(len(ok))]

                def pooled(i, Am=A_mat, Bm=B_mat):
                    return M.kripp_pair(Am[i].ravel(), Bm[i].ravel(), "nominal")

                row.update(
                    n=len(ok),
                    **M.set_agreement(sets_a, sets_b),
                    percent_agreement=float(np.mean(A_mat == B_mat)) if len(ok) else np.nan,
                    cohen_kappa=float(np.mean(kappas)) if kappas else np.nan,
                    kripp_alpha=pooled(np.arange(len(ok))) if len(ok) else np.nan,
                    gwet_ac1=M.gwet_ac1(A_mat.ravel(), B_mat.ravel(), categories=[0.0, 1.0]) if len(ok) else np.nan,
                    micro_precision=micro_p,
                    micro_recall=micro_r,
                    micro_f1=(2 * micro_p * micro_r / (micro_p + micro_r)) if (micro_p + micro_r) > 0 else (0.0 if tp + fp + fn else np.nan),
                    macro_f1=float(np.nanmean(f1s)) if f1s else np.nan,
                )
                row["alpha_ci"] = M.bootstrap_idx(pooled, len(ok), n_boot, seed)
                row["kappa_ci"] = (np.nan, np.nan)
                row["cronbach_alpha"] = M.cronbach_alpha(A_mat, B_mat) if len(ok) else np.nan
                row["cronbach_ci"] = M.bootstrap_idx(lambda i, Am=A_mat, Bm=B_mat: M.cronbach_alpha(Am[i], Bm[i]), len(ok), n_boot, seed)

            else:  # count
                a = pd.to_numeric(da.loc[ids, v.id], errors="coerce").values
                b = pd.to_numeric(db.loc[ids, v.id], errors="coerce").values
                pa_, pb_ = M.paired(a, b)
                pa_, pb_ = pa_.astype(float), pb_.astype(float)
                row.update(n=len(pa_), kripp_alpha=M.kripp_pair(pa_, pb_, v.level), **M.count_stats(pa_, pb_))
                row["percent_agreement"] = row.get("exact_agreement", np.nan)
                row["alpha_ci"] = M.bootstrap_idx(lambda i: M.kripp_pair(pa_[i], pb_[i], v.level), len(pa_), n_boot, seed)
                row["kappa_ci"] = (np.nan, np.nan)
                row["cronbach_alpha"] = M.cronbach_alpha(pa_, pb_)
                row["cronbach_ci"] = M.bootstrap_idx(lambda i: M.cronbach_alpha(pa_[i], pb_[i]), len(pa_), n_boot, seed)

            row["alpha_ci_low"], row["alpha_ci_high"] = row.pop("alpha_ci")
            row["kappa_ci_low"], row["kappa_ci_high"] = row.pop("kappa_ci")
            row["cronbach_ci_low"], row["cronbach_ci_high"] = row.pop("cronbach_ci", (np.nan, np.nan))
            row["verdict"] = verdict(row.get("kripp_alpha", np.nan), th)
            var_rows.append(row)

            # disagreements, for prompt / codebook refinement
            for i in ids:
                va, vb = _fmt(v, da.loc[i]), _fmt(v, db.loc[i])
                if va is None or vb is None:
                    continue
                if v.type == "count":
                    same = float(va) == float(vb)
                else:
                    same = va == vb
                if not same:
                    dis_rows.append({
                        "pair": pair, "variable": v.id, "article_id": i,
                        "headline": headline.get(i, da.loc[i].get("headline", db.loc[i].get("headline", ""))),
                        f"value_a": va, f"value_b": vb,
                        "rationale_a": da.loc[i].get(f"rationale__{v.id}", ""),
                        "rationale_b": db.loc[i].get(f"rationale__{v.id}", ""),
                    })

    # Krippendorff's alpha across ALL coders (only meaningful with >= 3)
    all_rows = []
    if len(names) >= 3:
        ids = sorted(set().union(*[set(d.index) for d in coders.values()]))
        for v in task.coded_variables:
            if v.type == "multi":
                data = [np.concatenate([pd.to_numeric(coders[n].reindex(ids)[c], errors="coerce").values for c in v.columns]) for n in names]
                level = "nominal"
            else:
                data = [coders[n].reindex(ids)[v.id].values for n in names]
                level = v.level if v.type == "count" else "nominal"
            al = M.krippendorff_alpha(data, level)
            all_rows.append({"coders": ", ".join(names), "variable": v.id, "type": v.type, "kripp_alpha": al, "verdict": verdict(al, th)})

    var_df = pd.DataFrame(var_rows)
    lead = ["pair", "variable", "type", "n", "kripp_alpha", "alpha_ci_low", "alpha_ci_high", "cohen_kappa",
            "kappa_ci_low", "kappa_ci_high", "cronbach_alpha", "cronbach_ci_low", "cronbach_ci_high",
            "gwet_ac1", "percent_agreement", "verdict"]
    var_df = var_df[[c for c in lead if c in var_df] + [c for c in var_df if c not in lead]]
    return {
        "variable_summary": var_df,
        "category_summary": pd.DataFrame(cat_rows),
        "all_coders_alpha": pd.DataFrame(all_rows),
        "confusion_matrices": pd.DataFrame(conf_rows),
        "disagreements": pd.DataFrame(dis_rows),
    }


def _cat_row(pair: str, v: Variable, lbl: str, a: np.ndarray, b: np.ndarray) -> dict:
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    prf = M.binary_prf(a, b)
    n = int(np.sum(~np.isnan(a) & ~np.isnan(b)))
    return {
        "pair": pair, "variable": v.id, "category": lbl, "n": n,
        "prevalence_a": float(np.nanmean(a)) if n else np.nan,
        "prevalence_b": float(np.nanmean(b)) if n else np.nan,
        "percent_agreement": M.percent_agreement(a, b),
        "cohen_kappa": M.cohen_kappa(a, b),
        "kripp_alpha": M.kripp_pair(a, b, "nominal"),
        "gwet_ac1": M.gwet_ac1(a, b, categories=[0.0, 1.0]),
        **prf,
    }


METRIC_NOTES = [
    ("kripp_alpha", "Krippendorff's alpha (Hayes & Krippendorff, 2007). Nominal for categories; ratio (default) for counts. Multi-response: pooled over all article x category 0/1 decisions."),
    ("alpha_ci_low/high", "95% percentile bootstrap CI, resampling articles."),
    ("cohen_kappa", "Cohen's kappa. Multi-response: mean of per-category kappas (undefined categories skipped)."),
    ("cronbach_alpha", "Cronbach's alpha with the two coders as items (k/(k-1) * (1 - sum var_coder / var_sum)); 95% CI by bootstrap. Consistency, not exact agreement: a coder who is systematically higher can still score high. Single-response: one-vs-rest 0/1 indicators pooled; multi-response: pooled article x category 0/1 decisions; counts: the counts."),
    ("gwet_ac1", "Gwet's AC1; stable when a category is very rare or very common (kappa paradox)."),
    ("percent_agreement", "Share of identical decisions (multi-response: per article x category)."),
    ("exact_match / mean_jaccard", "Multi-response: identical label sets / mean Jaccard overlap of the label sets."),
    ("precision / recall / f1", "coder_b judged against coder_a (put the human or gold standard as --reference so it is coder_a)."),
    ("icc_2_1 / mae / within1_agreement", "Count variables: ICC(2,1) absolute agreement; mean absolute error; share within +-1."),
    ("verdict", "Based on kripp_alpha: >= acceptable threshold -> acceptable; >= tentative -> tentative; else revise (Krippendorff, 2004: .800 / .667)."),
    ("n/a", "Metric undefined, usually because both coders used a single category for every article (no variation)."),
]


def write_report(results: dict[str, pd.DataFrame], out_dir: Path, meta: dict, problems: list[str]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx = out_dir / "reliability_report.xlsx"
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
        info = pd.DataFrame(
            [("generated", meta.get("generated")), ("task", meta.get("task")), ("coders", meta.get("coders")),
             ("reference", meta.get("reference")), ("thresholds", meta.get("thresholds")), ("bootstrap", meta.get("n_boot"))]
            + [(k, v) for k, v in METRIC_NOTES]
            + [("input problem", p) for p in problems],
            columns=["item", "value"],
        )
        info.to_excel(xw, sheet_name="README", index=False)
        for name, df in results.items():
            if len(df):
                df.to_excel(xw, sheet_name=name[:31], index=False)
    for name, df in results.items():
        if len(df):
            df.to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8-sig")

    # Markdown summary
    vs = results["variable_summary"]
    lines = [f"# Reliability report — {meta.get('task')}", "", f"Generated {meta.get('generated')}. Coders: {meta.get('coders')}.", ""]
    if problems:
        lines += [f"**{len(problems)} input problem(s)** — see README sheet.", ""]
    for pair, g in vs.groupby("pair", sort=False):
        lines += [f"## {pair}", "", "| variable | type | n | α [95% CI] | Cronbach α [95% CI] | κ | AC1 | % agree | verdict |", "|---|---|---|---|---|---|---|---|---|"]
        for _, r in g.iterrows():
            def f(x):
                return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.3f}"
            lines.append(f"| {r['variable']} | {r['type']} | {r['n']} | {f(r['kripp_alpha'])} [{f(r['alpha_ci_low'])}, {f(r['alpha_ci_high'])}] | "
                         f"{f(r.get('cronbach_alpha'))} [{f(r.get('cronbach_ci_low'))}, {f(r.get('cronbach_ci_high'))}] | "
                         f"{f(r.get('cohen_kappa'))} | {f(r.get('gwet_ac1'))} | {f(r.get('percent_agreement'))} | {r['verdict']} |")
        lines.append("")
    if len(results["all_coders_alpha"]):
        lines += ["## All coders (Krippendorff's α)", "", results["all_coders_alpha"].to_markdown(index=False) if _has_tabulate() else results["all_coders_alpha"].to_string(index=False), ""]
    (out_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    return xlsx


def _has_tabulate() -> bool:
    try:
        import tabulate  # noqa: F401
        return True
    except ImportError:
        return False
