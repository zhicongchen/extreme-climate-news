#!/usr/bin/env python3
"""Merge earlier human / AI screening decisions with a new screening run.

    python news_selection/runs/pilot_450/merge_screening_ratings.py      (from the repository root)

Works on the folder it sits in, so it needs no API access and no run name.

Reads  input_cases.csv  (article_id, Sample_ID, Human_Decision, AI_Decision, Agreement,
AI_Exclusion_Criterion, in_pilot_97; built from Human_AI_Screening_Comparison_450.xlsx) and
the coded.csv of every model run listed in MODEL_RUNS (one subfolder per prompt version and model:
v1_gpt6_luna/, v1_gpt6_1_terra/, v1_gpt6_1_sol/, ...), and writes merged_results.csv and reliability_alpha.csv here:

The gpt6_luna ratings of the 97 cases in in_pilot_97 come from the earlier pilot_97_disagreement
run (same prompt hash and model); the other 353 were coded later into v1_gpt6_luna/results.jsonl.
Other models were run on all 450 with the same prompt, e.g.
    python run.py code --task news_selection/v1 --ids-file news_selection/runs/pilot_450/ids_450.csv \
        --run-name pilot_450/v1_gpt6_1_terra --model gpt-6.1-terra

    article_id, sample_id, human, gpt_chat, gpt6_luna, gpt6_1_terra, gpt6_1_sol   <- ratings, Include = 1 / Exclude = 0
    *_label columns, <model>_reason, <model>_status, metadata          <- for reading, not for alpha

The rating columns are ready for Krippendorff's alpha (nominal) or Cronbach's alpha
(treat Include/Exclude as 1/0). Rows a model run could not code are empty in its column; a model
whose run folder does not exist yet is skipped. Also writes reliability_alpha.csv: Krippendorff's
alpha (nominal) and Cronbach's alpha (raters as items) for every rater pair, for
human + gpt_chat + gpt6_luna, and for all raters, with bootstrap 95% CIs, over all 450 cases.
"""
from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RUN = Path(__file__).resolve().parent       # news_selection/runs/pilot_450/
ROOT = RUN.parents[2]                        # repository root
sys.path.insert(0, str(ROOT))
from codes.task import load_task  # noqa: E402
from codes.data import load_articles  # noqa: E402
from codes.metrics import krippendorff_alpha  # noqa: E402

CODE = {"Include": 1, "Exclude": 0}
N_BOOT = 1000
# rater column -> run subfolder holding its coded.csv (python run.py code --run-name pilot_450/<subfolder>)
MODEL_RUNS = {"gpt6_luna": "v1_gpt6_luna", "gpt6_1_terra": "v1_gpt6_1_terra", "gpt6_1_sol": "v1_gpt6_1_sol"}


def cronbach_alpha(data: np.ndarray) -> float:
    """Raters x units, complete units only. Raters are the 'items': k/(k-1) * (1 - sum var_i / var_total)."""
    x = data[:, ~np.isnan(data).any(axis=0)]
    k = x.shape[0]
    total_var = x.sum(axis=0).var(ddof=1)
    if k < 2 or total_var == 0:
        return np.nan
    return k / (k - 1) * (1 - x.var(axis=1, ddof=1).sum() / total_var)


def boot_ci(stat, data: np.ndarray, rng) -> tuple[float, float]:
    n = data.shape[1]
    b = np.array([stat(data[:, rng.integers(0, n, n)]) for _ in range(N_BOOT)])
    b = b[np.isfinite(b)]
    return (float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))) if len(b) else (np.nan, np.nan)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", default="news_selection/v1")
    a = ap.parse_args()

    run = RUN
    cases = pd.read_csv(run / "input_cases.csv", dtype=str)
    arts = load_articles(load_task(a.task))
    master = arts.set_index("article_id")

    models = {}
    for name, sub in MODEL_RUNS.items():
        p = run / sub / "coded.csv"
        if not p.exists():
            print(f"[skip] {name}: {p} not found")
            continue
        new = pd.read_csv(p, dtype=str)[["article_id", "status", "decision", "reason"]]
        assert not new["article_id"].duplicated().any(), f"duplicate article_id in {p}"
        models[name] = cases[["article_id"]].merge(new, on="article_id", how="left")

    out = pd.DataFrame({
        "article_id": cases["article_id"],
        "sample_id": cases["Sample_ID"],
        "human": cases["Human_Decision"].map(CODE),
        "gpt_chat": cases["AI_Decision"].map(CODE),
        **{name: m["decision"].map(CODE) for name, m in models.items()},
        "human_label": cases["Human_Decision"],
        "gpt_chat_label": cases["AI_Decision"],
    })
    for name, m in models.items():
        out[f"{name}_label"] = m["decision"]
        out[f"{name}_reason"] = m["reason"]
        out[f"{name}_status"] = m["status"]
    out["human_gpt_chat_agreement"] = cases["Agreement"]
    out["gpt_chat_exclusion_criterion"] = cases["AI_Exclusion_Criterion"]
    out["in_pilot_97"] = cases["in_pilot_97"].astype(int)
    for col in ("Newspaper", "Region", "Publication_Date"):
        if col in master.columns:
            out[col.lower()] = out["article_id"].map(master[col])
    raters = ["human", "gpt_chat", *models]
    for c in raters:
        out[c] = out[c].astype("Int64")
    out = out.sort_values("sample_id", key=lambda s: s.str[1:].astype(int)).reset_index(drop=True)
    p = run / "merged_results.csv"
    out.to_csv(p, index=False, encoding="utf-8-sig")
    print(f"{len(out)} cases -> {p}")
    for name in models:
        print(f"{name} missing: {out[name].isna().sum()}")

    # Krippendorff's alpha (nominal) and Cronbach's alpha (raters as items, Include = 1),
    # pairwise, human + gpt_chat + gpt6_luna, and across all raters, with bootstrap 95% CIs
    combos = list(itertools.combinations(raters, 2))
    for c in (("human", "gpt_chat", "gpt6_luna"), tuple(raters)):
        if len(c) > 2 and set(c) <= set(raters) and c not in combos:
            combos.append(c)
    vals = {r: out[r].astype("float").to_numpy() for r in raters}
    kripp = lambda d: krippendorff_alpha(d, "nominal")  # noqa: E731
    rows = []
    for combo in combos:
        data = np.vstack([vals[r] for r in combo])
        both = ~np.isnan(data).any(axis=0)
        k_lo, k_hi = boot_ci(kripp, data, np.random.default_rng(42))
        c_lo, c_hi = boot_ci(cronbach_alpha, data, np.random.default_rng(42))
        rows.append({
            "raters": " + ".join(combo), "n_units": int(both.sum()),
            "percent_agreement": float((data[:, both] == data[0, both]).all(axis=0).mean()),
            "kripp_alpha_nominal": kripp(data), "kripp_ci95_low": k_lo, "kripp_ci95_high": k_hi,
            "cronbach_alpha": cronbach_alpha(data), "cronbach_ci95_low": c_lo, "cronbach_ci95_high": c_hi,
        })
    res = pd.DataFrame(rows)
    p = run / "reliability_alpha.csv"
    res.to_csv(p, index=False, encoding="utf-8-sig")
    (run / "krippendorff_alpha.csv").unlink(missing_ok=True)      # superseded by reliability_alpha.csv
    with pd.option_context("display.width", 250, "display.float_format", "{:.3f}".format):
        print(res.to_string(index=False))
    print(f"-> {p}  ({N_BOOT} bootstrap resamples)")


if __name__ == "__main__":
    main()
