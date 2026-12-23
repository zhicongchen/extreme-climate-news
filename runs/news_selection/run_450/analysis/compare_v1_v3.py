#!/usr/bin/env python3
"""Reliability of screening prompt v3 (criteria v2.4) and its comparison with v1 (criteria v2.3).

    python runs/news_selection/run_450/analysis/compare_v1_v3.py      (from the repository root)

v1 and v3 have the same design (the formal prompt from docs/, verbatim, with 13 examples); only the
document changed: Formal News Screening Prompt v1.1 -> v1.2, i.e. criteria v2.3 -> v2.4 (study region
only) and Example 12 replaced. Statistics, resamples and seed are those of merge_screening_ratings.py
and compare_v1_v2.py. Needs merged_results.csv (v1) and ../prompts/v3/<model>/coded.csv; no API access.

The human decisions were made with criteria v2.2, before the study-region-only rule, so part of the
v3 disagreement can come from the change of criteria and not from the model.

Writes here:
    reliability_alpha_v3.csv   agreement and Krippendorff's alpha [95% CI] for every rater pair and for
                               all raters, same columns as reliability_alpha.csv (v1)
    compare_v1_v3.csv          per model and prompt: agreement and alpha with the human, inclusions,
                               disagreements by direction; v3 rows add the paired difference in alpha and
                               McNemar's exact test. subset "no_demonstrations" leaves out the articles
                               that are few-shot examples inside the prompt
    compare_v1_v3_changes.csv  every article on which a model's decision changed from v1 to v3
    v3_review_cases.csv        articles on which at least two v3 models differ from the human, with each
                               model's reason; researcher_ruling is filled in by hand and kept on rebuild
"""
from __future__ import annotations

import itertools
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent            # runs/news_selection/run_450/analysis/
sys.path.insert(0, str(HERE))
from compare_v1_v2 import CODE, MODELS, RUN, describe, mcnemar_exact, paired_delta  # noqa: E402
from merge_screening_ratings import boot_ci, krippendorff_alpha, pct_agree  # noqa: E402

# Articles of the pilot that are also examples 02, 03, 04 and 13 of the formal prompt (v1.1 and v1.2)
DEMONSTRATIONS = ["MDN-01703", "SMD-00399", "SMD-00396", "MPD-00200"]


def kripp_nominal(d: np.ndarray) -> float:
    return krippendorff_alpha(d, "nominal")


def alpha_row(job: tuple[tuple[str, ...], np.ndarray]) -> dict:
    combo, data = job
    k_lo, k_hi = boot_ci(kripp_nominal, data, np.random.default_rng(42))
    a_lo, a_hi = boot_ci(pct_agree, data, np.random.default_rng(42))
    return {"raters": " + ".join(combo), "n_units": int((~np.isnan(data).any(axis=0)).sum()),
            "percent_agreement": pct_agree(data), "agree_ci95_low": a_lo, "agree_ci95_high": a_hi,
            "kripp_alpha_nominal": kripp_nominal(data), "kripp_ci95_low": k_lo, "kripp_ci95_high": k_hi}


def model_rows(job: tuple[str, str, pd.Series, pd.Series, pd.Series]) -> list[dict]:
    subset, label, h, a, b = job
    ok = a.notna() & b.notna()
    d, lo, hi = paired_delta(h[ok], a[ok], b[ok])
    toward, away = int(((b == h) & (a != h))[ok].sum()), int(((a == h) & (b != h))[ok].sum())
    new = describe(label, "v3", h, b)
    new.update(delta_alpha=round(d, 3), delta_ci95_low=round(lo, 3), delta_ci95_high=round(hi, 3),
               toward_human=toward, away_from_human=away, mcnemar_p=round(mcnemar_exact(toward, away), 3))
    return [{"subset": subset, **describe(label, "v1", h, a)}, {"subset": subset, **new}]


def main() -> None:
    ids = pd.read_csv(RUN / "samples" / "ids.csv")["article_id"]
    merged = pd.read_csv(HERE / "merged_results.csv", encoding="utf-8-sig").set_index("article_id").reindex(ids)
    human = merged["human_label"]
    v1 = {m: merged[f"{m}_label"] for m in MODELS}
    full = {}
    for m in MODELS:
        c = pd.read_csv(RUN / "prompts" / "v3" / m / "coded.csv", encoding="utf-8-sig")
        assert not c["article_id"].duplicated().any() and set(c["article_id"]) == set(ids), f"v3 {m}: article list differs"
        full[m] = c.set_index("article_id").reindex(ids)
        missing = int(full[m]["decision"].isna().sum())
        if missing:
            print(f"[warn] v3 {m}: {missing} of {len(ids)} articles without a decision")
    v3 = {m: full[m]["decision"] for m in MODELS}

    ratings = {"human": human, "gpt_chat": merged["gpt_chat_label"], **v3}
    vals = {k: s.map(CODE).to_numpy(float) for k, s in ratings.items()}
    combos = [*itertools.combinations(ratings, 2), tuple(MODELS), ("human", *MODELS), tuple(ratings)]
    keep = ~ids.isin(DEMONSTRATIONS).to_numpy()
    jobs = [(subset, label, human[k], v1[m][k], v3[m][k])
            for subset, k in (("all", np.ones(len(ids), bool)), ("no_demonstrations", keep))
            for m, label in MODELS.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        alpha = pool.map(alpha_row, [(c, np.vstack([vals[r] for r in c])) for c in combos])
        rows = pool.map(model_rows, jobs)
        alpha, rows = pd.DataFrame(alpha), pd.DataFrame(itertools.chain.from_iterable(rows))
    alpha.to_csv(HERE / "reliability_alpha_v3.csv", index=False, encoding="utf-8-sig")
    rows.to_csv(HERE / "compare_v1_v3.csv", index=False)

    head = full["gpt6_1_terra"]["headline"]
    changes = [{"article_id": i, "headline": head[i], "model": label, "human": human[i], "v1": v1[m][i], "v3": v3[m][i],
                "toward_human": int(v3[m][i] == human[i]), "v1_reason": merged.loc[i, f"{m}_reason"],
                "v3_reason": full[m].loc[i, "reason"]}
               for m, label in MODELS.items() for i in ids
               if pd.notna(v1[m][i]) and pd.notna(v3[m][i]) and v1[m][i] != v3[m][i]]
    pd.DataFrame(changes).to_csv(HERE / "compare_v1_v3_changes.csv", index=False, encoding="utf-8-sig")

    p = HERE / "v3_review_cases.csv"
    old = pd.read_csv(p, encoding="utf-8-sig").set_index("article_id")["researcher_ruling"] if p.exists() else {}
    review = []
    for i in ids:
        differ = [m for m in MODELS if pd.notna(v3[m][i]) and v3[m][i] != human[i]]
        if len(differ) >= 2:
            review.append({"article_id": i, "headline": head[i], "human": human[i], "models_differing": len(differ),
                           **{f"v3_{m}": v3[m][i] for m in MODELS},
                           **{f"reason_{m}": full[m].loc[i, "reason"] for m in MODELS},
                           "researcher_ruling": old.get(i, "")})
    review = pd.DataFrame(review).sort_values(["human", "models_differing", "article_id"], ascending=[False, False, True])
    review.to_csv(p, index=False, encoding="utf-8-sig")

    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:.3f}".format):
        print(alpha.to_string(index=False), "\n")
        print(rows.drop(columns=["include_rate"]).to_string(index=False), "\n")
        print(pd.DataFrame(changes).groupby(["model", "human", "v1", "v3"]).size().to_string(), "\n")
        print(review.groupby(["human", "models_differing"]).size().to_string())


if __name__ == "__main__":
    main()
