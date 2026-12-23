#!/usr/bin/env python3
"""Figure for the screening prompt comparison, v1 (criteria v2.3) vs v3 (criteria v2.4).

    python runs/news_selection/run_450/analysis/plot_compare_v1_v3.py      (from the repository root)

Run compare_v1_v3.py first; reads compare_v1_v3.csv (and the earlier AI screening, a reference
point, from compare_v1_v2.csv) and writes compare_v1_v3_agreement.png/.pdf:
    (a) Krippendorff's alpha between the human coder and each model, with v1 and with v3
        (bootstrap 95% CI), on the same 450 articles;
    (b) the paired difference in alpha, v3 - v1 (bootstrap 95% CI over the same articles). This is
        the test of a change: the intervals in (a) overlap although the articles are the same;
    (c) the disagreements with the human, by direction.
Style and colors follow plot_compare_v1_v2.py; v1 keeps its color and v3 has its own.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent             # runs/news_selection/run_450/analysis/
sys.path.insert(0, str(HERE))
from plot_compare_v1_v2 import CHAT, draw, pd  # noqa: E402

V3 = "#c2378f"                                     # prompt v3 (validated with V1 and V2)


def main() -> None:
    df = pd.read_csv(HERE / "compare_v1_v3.csv")
    ref = pd.read_csv(HERE / "compare_v1_v2.csv")
    draw(df[df.subset == "all"], ref[ref.rater == CHAT].iloc[0], "v3", V3, "v1 (criteria v2.3)", "v3 (criteria v2.4)")


if __name__ == "__main__":
    main()
