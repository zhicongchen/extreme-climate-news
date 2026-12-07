#!/usr/bin/env python3
"""Merge earlier human / AI screening decisions with a new screening run.

    python runs/pilot_450/merge_screening_ratings.py      (from workflow/)

Works on the folder it sits in, so it needs no API access and no run name.

Reads  input_cases.csv  (article_id, Sample_ID, Human_Decision, AI_Decision, Agreement,
AI_Exclusion_Criterion, in_pilot_97; built from Human_AI_Screening_Comparison_450.xlsx) and
coded.csv in this folder, and writes merged_results.csv:

The gpt6_luna ratings of the 97 cases in in_pilot_97 come from the earlier pilot_97_disagreement
run (same prompt hash and model); the other 353 were coded later into the same results.jsonl.

    article_id, sample_id, human, gpt_chat, gpt6_luna       <- ratings, Include = 1 / Exclude = 0
    *_label columns, gpt6_luna_reason, gpt6_luna_status, metadata   <- for reading, not for alpha

The three rating columns are ready for Krippendorff's alpha (nominal) or Cronbach's alpha
(treat Include/Exclude as 1/0). Rows the new run could not code have an empty gpt6_luna.
Also writes reliability_alpha.csv: Krippendorff's alpha (nominal) and Cronbach's alpha
(raters as items) per rater pair and for all three, with bootstrap 95% CIs, for all 450 cases
and for the subsets in_pilot_97 = 1 / 0.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RUN = Path(__file__).resolve().parent       # runs/<run>/
ROOT = RUN.parents[1]                        # workflow/
sys.path.insert(0, str(ROOT))
from codes.task import load_task  # noqa: E402
from codes.data import load_articles  # noqa: E402
from codes.metrics import krippendorff_alpha  # noqa: E402

CODE = {"Include": 1, "Exclude": 0}
N_BOOT = 1000
COMBOS = [("human", "gpt_chat"), ("human", "gpt6_luna"), ("gpt_chat", "gpt6_luna"), ("human", "gpt_chat", "gpt6_luna")]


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
    ap.add_argument("--task", default="screening")
    a = ap.parse_args()

    run = RUN
    cases = pd.read_csv(run / "input_cases.csv", dtype=str)
    new = pd.read_csv(run / "coded.csv", dtype=str)
    arts = load_articles(load_task(a.task))
    master = arts.set_index("article_id")

    m = cases.merge(new[["article_id", "status", "decision", "reason"]], on="article_id", how="left")
    assert len(m) == len(cases), "duplicate article_id in coded.csv"
    out = pd.DataFrame({
        "article_id": m["article_id"],
        "sample_id": m["Sample_ID"],
        "human": m["Human_Decision"].map(CODE),
        "gpt_chat": m["AI_Decision"].map(CODE),
        "gpt6_luna": m["decision"].map(CODE),
        "human_label": m["Human_Decision"],
        "gpt_chat_label": m["AI_Decision"],
        "gpt6_luna_label": m["decision"],
        "gpt6_luna_reason": m["reason"],
        "gpt6_luna_status": m["status"],
        "human_gpt_chat_agreement": m["Agreement"],
        "gpt_chat_exclusion_criterion": m["AI_Exclusion_Criterion"],
        "in_pilot_97": m["in_pilot_97"].astype(int),
    })
    for col in ("Newspaper", "Region", "Publication_Date"):
        if col in master.columns:
            out[col.lower()] = out["article_id"].map(master[col])
    for c in ("human", "gpt_chat", "gpt6_luna"):
        out[c] = out[c].astype("Int64")
    out = out.sort_values("sample_id", key=lambda s: s.str[1:].astype(int)).reset_index(drop=True)
    p = run / "merged_results.csv"
    out.to_csv(p, index=False, encoding="utf-8-sig")
    print(f"{len(out)} cases -> {p}")
    print(f"gpt6_luna missing: {out['gpt6_luna'].isna().sum()}")

    # Krippendorff's alpha (nominal) and Cronbach's alpha (raters as items, Include = 1),
    # pairwise and across all three raters, with bootstrap 95% CIs
    raters = ["human", "gpt_chat", "gpt6_luna"]
    vals = {r: out[r].astype("float").to_numpy() for r in raters}
    kripp = lambda d: krippendorff_alpha(d, "nominal")  # noqa: E731
    rows = []
    subsets = {"all_450": np.ones(len(out), bool), "pilot_97": out["in_pilot_97"].eq(1).to_numpy(),
               "new_353": out["in_pilot_97"].eq(0).to_numpy()}
    for (sub, mask), combo in [(s, c) for s in subsets.items() for c in COMBOS]: 
        data = np.vstack([vals[r][mask] for r in combo])
        both = ~np.isnan(data).any(axis=0)
        k_lo, k_hi = boot_ci(kripp, data, np.random.default_rng(42))
        c_lo, c_hi = boot_ci(cronbach_alpha, data, np.random.default_rng(42))
        rows.append({
            "subset": sub, "raters": " + ".join(combo), "n_units": int(both.sum()),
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
