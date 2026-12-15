#!/usr/bin/env python3
"""Compare screening prompt v1.1 with v1.2 on the check subset of the 450-article pilot.

    python runs/screening/pilot_450/compare_v1.1_v1.2.py      (from workflow/)

Subset: samples/screening/pilot_450_v1.2_check/ids.csv, built from merged_results.csv:
    disagreement  the 39 articles where all three v1.1 models agreed with each other but not with the human
    control       60 articles where all three v1.1 models agreed with the human (30 Include, 30 Exclude)
    split         articles on which the three v1.1 models disagreed among themselves
Demonstration articles of either version are left out.

Reads v1.1 decisions from merged_results.csv and every v1.2 run folder v1.2_<model>/coded.csv, e.g.
    python run.py code --task screening/v1.2 --ids-file samples/screening/pilot_450_v1.2_check/ids.csv \
        --run-name screening/pilot_450/v1.2_gpt6_1_terra --model gpt-6.1-terra
and writes compare_v1.1_v1.2.csv (agreement with the human by group and rater) and
compare_v1.2_rules.csv (which checklist rule decided each v1.2 disagreement with the human).

The subset over-represents hard cases by design: use it to compare versions, not to estimate
reliability. Report reliability only from a full run on the 450 pilot or the held-out test sample.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent            # runs/screening/pilot_450/
ROOT = HERE.parents[2]                             # workflow/
sys.path.insert(0, str(ROOT))
from codes.metrics import krippendorff_alpha  # noqa: E402

IDS = ROOT / "samples" / "screening" / "pilot_450_v1.2_check" / "ids.csv"
CODE = {"Include": 1, "Exclude": 0}


def main() -> None:
    sub = pd.read_csv(IDS)
    merged = pd.read_csv(HERE / "merged_results.csv").set_index("article_id")
    raters = {f"v1.1 {m}": merged[f"{m}_label"] for m in ("gpt6_luna", "gpt6_1_terra", "gpt6_1_sol")}
    extra = {}
    for run in sorted(HERE.glob("v1.2_*/coded.csv")):
        c = pd.read_csv(run).set_index("article_id")
        name = f"v1.2 {run.parent.name[5:]}"
        raters[name] = c["decision"]
        extra[name] = c
    if not extra:
        print("No v1.2 run folders yet (runs/screening/pilot_450/v1.2_<model>/coded.csv).")

    rows = []
    for name, labels in raters.items():
        s = sub.assign(llm=sub["article_id"].map(labels))
        for group, g in list(s.groupby("group")) + [("all", s)]:
            g = g.dropna(subset=["llm"])
            if g.empty:
                continue
            row = {"rater": name, "group": group, "n": len(g),
                   "agree_with_human": round(float((g["llm"] == g["human"]).mean()), 3),
                   "include_rate": round(float((g["llm"] == "Include").mean()), 3)}
            if group == "all":
                data = [g["human"].map(CODE).tolist(), g["llm"].map(CODE).tolist()]
                row["kripp_alpha"] = round(float(krippendorff_alpha(data, "nominal")), 3)
            if name in extra:
                c = extra[name].reindex(g["article_id"])
                row["borderline_rate"] = round(float((c["case_clarity"] == "Borderline").mean()), 3)
                row["model_vs_derived_conflict"] = int((c["model_decision"] != c["decision"]).sum())
            rows.append(row)
    res = pd.DataFrame(rows)
    res.to_csv(HERE / "compare_v1.1_v1.2.csv", index=False)
    print(res.to_string(index=False))

    rule_rows = []
    for name, c in extra.items():
        s = sub.set_index("article_id").join(c[["decision", "decision_rule", "case_clarity"]], how="inner")
        wrong = s[s["decision"] != s["human"]]
        for (grp, rule), n in wrong.groupby(["group", "decision_rule"]).size().items():
            rule_rows.append({"rater": name, "group": grp, "decision_rule": rule, "n_disagree_with_human": int(n)})
    if rule_rows:
        rr = pd.DataFrame(rule_rows)
        rr.to_csv(HERE / "compare_v1.2_rules.csv", index=False)
        print("\nRule behind each v1.2 disagreement with the human:\n" + rr.to_string(index=False))


if __name__ == "__main__":
    main()
