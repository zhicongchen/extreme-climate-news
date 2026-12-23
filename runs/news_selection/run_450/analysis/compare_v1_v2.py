#!/usr/bin/env python3
"""Compare screening prompt v1 (docs-based) with v2 (criterion checklist) on the full 450-article pilot.

    python runs/news_selection/run_450/analysis/compare_v1_v2.py      (from the repository root)

Each model coded the same 450 articles (../samples/ids.csv) with both prompts:
    v1  merged_results.csv (<model>_label), built by merge_screening_ratings.py
    v2  ../prompts/v2/<model>/coded.csv, e.g.
        python run.py code --task news_selection/run_450/v2 \
            --run-name gpt6_1_terra --model gpt-6.1-terra
Every comparison is between the human coder and one rater; models are not compared with each
other. The earlier AI screening (gpt_chat, from the comparison workbook) has no v2 and is a
reference only. Krippendorff's alpha (nominal) with bootstrap 95% CIs uses the same method,
resamples and seed as reliability_alpha.csv.

Writes here:
    compare_v1_v2.csv          per rater and prompt: agreement, alpha [95% CI], inclusions,
                               disagreements by direction (v2: Borderline rate, decision conflicts)
    compare_v1_v2_changes.csv  per model: decisions changed v1 -> v2, and how many moved toward /
                               away from the human decision
    compare_v2_rules.csv       per model: the checklist rule that decided each v2 disagreement
    compare_v1_v2_shared.csv   articles on which all three models gave the same decision and it
                               differed from the human (the systematic gap), under v1 and under v2
    v2_review_cases.csv        review sheet: the v2 systematic-gap articles with each model's rule and
                               GPT-6.1 Terra's reason; tentative_pattern and researcher_ruling are filled
                               in by hand and kept when the sheet is rebuilt
For each model, the v2 row of compare_v1_v2.csv also gives the paired difference in alpha (v2 - v1,
bootstrap 95% CI over the same resampled articles) and an exact McNemar test of agreement.
"""
from __future__ import annotations

import sys
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent            # runs/news_selection/run_450/analysis/
ROOT = HERE.parents[3]                             # repository root
RUN = HERE.parent                                  # runs/news_selection/run_450/
sys.path.insert(0, str(ROOT))
from codes.metrics import krippendorff_alpha  # noqa: E402

CODE = {"Include": 1, "Exclude": 0}
N_BOOT = 1000
MODELS = {"gpt6_luna": "GPT-6 Luna", "gpt6_1_terra": "GPT-6.1 Terra", "gpt6_1_sol": "GPT-6.1 Sol"}


def kripp(h: pd.Series, r: pd.Series) -> float:
    return float(krippendorff_alpha([h.map(CODE).tolist(), r.map(CODE).tolist()], "nominal"))


def boot_ci(h: pd.Series, r: pd.Series) -> tuple[float, float]:
    """Same scheme as merge_screening_ratings.py: resample articles, 1,000 times, seed 42."""
    data = np.array([h.map(CODE).to_numpy(float), r.map(CODE).to_numpy(float)])
    rng = np.random.default_rng(42)
    n = data.shape[1]
    b = np.array([krippendorff_alpha(data[:, rng.integers(0, n, n)].tolist(), "nominal") for _ in range(N_BOOT)])
    return float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))


def paired_delta(h: pd.Series, a: pd.Series, b: pd.Series) -> tuple[float, float, float]:
    """alpha(h, b) - alpha(h, a) with a paired bootstrap 95% CI (same articles in both, seed 42)."""
    H, A, B = (x.map(CODE).to_numpy(float) for x in (h, a, b))
    rng = np.random.default_rng(42)
    n = len(H)
    d = []
    for _ in range(N_BOOT):
        i = rng.integers(0, n, n)
        d.append(krippendorff_alpha([H[i].tolist(), B[i].tolist()], "nominal")
                 - krippendorff_alpha([H[i].tolist(), A[i].tolist()], "nominal"))
    return kripp(h, b) - kripp(h, a), float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))


def mcnemar_exact(toward: int, away: int) -> float:
    """Two-sided exact McNemar test on the articles whose agreement with the human changed."""
    n, k = toward + away, min(toward, away)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, j) for j in range(k + 1)) / 2 ** n)


def describe(name: str, prompt: str, h: pd.Series, r: pd.Series, extra: pd.DataFrame | None = None) -> dict:
    ok = r.notna()
    h, r = h[ok], r[ok]
    lo, hi = boot_ci(h, r)
    row = {"rater": name, "prompt": prompt, "n": int(len(r)),
           "agreement": round(float((h == r).mean()), 3),
           "kripp_alpha": round(kripp(h, r), 3), "ci95_low": round(lo, 3), "ci95_high": round(hi, 3),
           "included": int((r == "Include").sum()), "include_rate": round(float((r == "Include").mean()), 3),
           "rater_include_human_exclude": int(((r == "Include") & (h == "Exclude")).sum()),
           "rater_exclude_human_include": int(((r == "Exclude") & (h == "Include")).sum())}
    if extra is not None:
        e = extra.reindex(r.index)
        coded = e["status"] == "ok"                 # Borderline is set only by the model (not for E1)
        e, wrong = e[coded], (r != h)[coded]
        row["borderline_rate"] = round(float((e["case_clarity"] == "Borderline").mean()), 3)
        row["borderline_rate_agree"] = round(float((e.loc[~wrong, "case_clarity"] == "Borderline").mean()), 3)
        row["borderline_rate_disagree"] = round(float((e.loc[wrong, "case_clarity"] == "Borderline").mean()), 3)
        row["decision_conflicts"] = int((e["model_decision"].notna() & (e["model_decision"] != e["decision"])).sum())
    return row


def main() -> None:
    ids = pd.read_csv(RUN / "samples" / "ids.csv")["article_id"]
    merged = pd.read_csv(HERE / "merged_results.csv", encoding="utf-8-sig").set_index("article_id").reindex(ids)
    human = merged["human_label"]

    v1 = {m: merged[f"{m}_label"] for m in MODELS}
    v2, v2_full = {}, {}
    for m in MODELS:
        p = RUN / "prompts" / "v2" / m / "coded.csv"
        if not p.exists():
            print(f"[skip] no v2 run for {m} (prompts/v2/{m}/)")
            continue
        c = pd.read_csv(p).set_index("article_id").reindex(ids)
        v2[m], v2_full[m] = c["decision"], c
        missing = int(c["decision"].isna().sum())
        if missing:
            print(f"[warn] v2 {m}: {missing} of {len(ids)} articles without a decision")

    rows = [describe("GPT (chat), earlier AI screening", "reference", human, merged["gpt_chat_label"])]
    for m, label in MODELS.items():
        rows.append(describe(label, "v1", human, v1[m]))
        if m in v2:
            row = describe(label, "v2", human, v2[m], v2_full[m])
            ok = v1[m].notna() & v2[m].notna()
            d, dlo, dhi = paired_delta(human[ok], v1[m][ok], v2[m][ok])
            tw = int(((v2[m] == human) & (v1[m] != human))[ok].sum())
            aw = int(((v1[m] == human) & (v2[m] != human))[ok].sum())
            row.update(delta_alpha=round(d, 3), delta_ci95_low=round(dlo, 3), delta_ci95_high=round(dhi, 3),
                       mcnemar_p=round(mcnemar_exact(tw, aw), 3))
            rows.append(row)
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "compare_v1_v2.csv", index=False)
    print(res.drop(columns=[c for c in res.columns if c.startswith("borderline_rate_")]).to_string(index=False))

    changes = []
    for m, label in MODELS.items():
        if m not in v2:
            continue
        a, b = v1[m], v2[m]
        ok = a.notna() & b.notna()
        a, b, h = a[ok], b[ok], human[ok]
        changed = a != b
        changes.append({"model": label, "n": int(ok.sum()), "changed": int(changed.sum()),
                        "exclude_to_include": int((changed & (b == "Include")).sum()),
                        "include_to_exclude": int((changed & (b == "Exclude")).sum()),
                        "toward_human": int((changed & (b == h)).sum()),
                        "away_from_human": int((changed & (a == h)).sum())})
    ch = pd.DataFrame(changes)
    ch["net_toward_human"] = ch["toward_human"] - ch["away_from_human"]
    ch.to_csv(HERE / "compare_v1_v2_changes.csv", index=False)
    print("\nDecisions changed from v1 to v2:\n" + ch.to_string(index=False))

    rule_rows = []
    for m, label in MODELS.items():
        if m not in v2:
            continue
        c = v2_full[m]
        wrong = c["decision"].notna() & (c["decision"] != human)
        for rule, n in c.loc[wrong, "decision_rule"].value_counts().items():
            direction = "v2 Include, human Exclude" if rule == "Include" else "v2 Exclude, human Include"
            rule_rows.append({"model": label, "decision_rule": rule, "direction": direction, "n": int(n)})
    rr = pd.DataFrame(rule_rows)
    rr.to_csv(HERE / "compare_v2_rules.csv", index=False)
    print("\nRule behind each v2 disagreement with the human:\n"
          + rr.pivot_table(index="decision_rule", columns="model", values="n", fill_value=0).to_string())

    shared = []
    for prompt, d in (("v1", v1), ("v2", v2)):
        if len(d) < len(MODELS):
            continue
        df = pd.DataFrame(d)
        same = df.notna().all(axis=1) & df.nunique(axis=1).eq(1)
        gap = same & (df.iloc[:, 0] != human)
        for aid in df.index[gap]:
            shared.append({"prompt": prompt, "article_id": aid, "human": human[aid], "models": df.loc[aid].iloc[0]})
    sh = pd.DataFrame(shared)
    sh.to_csv(HERE / "compare_v1_v2_shared.csv", index=False)
    if not sh.empty:
        s1, s2 = set(sh.loc[sh.prompt == "v1", "article_id"]), set(sh.loc[sh.prompt == "v2", "article_id"])
        print(f"\nAll three models agree and differ from the human: v1 {len(s1)}, v2 {len(s2)}; "
              f"in both {len(s1 & s2)}; only v1 {len(s1 - s2)}; only v2 {len(s2 - s1)}")
        print(sh.groupby(["prompt", "models"]).size().to_string())
        if len(v2) == len(MODELS):
            review_sheet(sh[sh.prompt == "v2"], human, v2_full)


def review_sheet(gap: pd.DataFrame, human: pd.Series, v2_full: dict) -> None:
    """Rebuild v2_review_cases.csv, keeping the hand-filled columns of the previous sheet."""
    p = HERE / "v2_review_cases.csv"
    manual = ["tentative_pattern", "researcher_ruling"]
    old = (pd.read_csv(p, encoding="utf-8-sig").set_index("article_id")[manual]
           if p.exists() else pd.DataFrame(columns=manual))
    t = v2_full["gpt6_1_terra"]
    rows = []
    for aid in gap["article_id"]:
        r = {"article_id": aid, "headline": t.loc[aid, "headline"], "human": human[aid],
             "v2_all_three": gap.set_index("article_id").loc[aid, "models"]}
        for m, label in MODELS.items():
            r[f"rule_{m}"] = v2_full[m].loc[aid, "decision_rule"]
        for c in ("inclusion_criteria", "geographic_basis", "case_clarity", "reason"):
            r[f"terra_{c}"] = t.loc[aid, c]
        for c in manual:
            r[c] = old[c].get(aid, "") if aid in old.index else ""
        rows.append(r)
    out = pd.DataFrame(rows).sort_values(["v2_all_three", "tentative_pattern", "article_id"])
    out.to_csv(p, index=False, encoding="utf-8-sig")
    print(f"-> {p.name}: {len(out)} articles; without a tentative pattern: "
          f"{int((out.tentative_pattern.fillna('') == '').sum())}")


if __name__ == "__main__":
    main()
