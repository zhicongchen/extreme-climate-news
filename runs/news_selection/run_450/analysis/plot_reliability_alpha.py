#!/usr/bin/env python3
"""Forest plot of reliability_alpha.csv (written by merge_screening_ratings.py).

    python runs/news_selection/run_450/analysis/plot_reliability_alpha.py      (from the repository root)

Two panels over all 450 cases: percent agreement and Krippendorff's alpha (nominal). Each rater
combination is a dot with its bootstrap 95% CI. Dashed lines mark Krippendorff's thresholds from config.yaml
(.667 tentative, .800 acceptable). Writes reliability_alpha.png and .pdf next to this script.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import yaml
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]

NAMES = {"human": "Human", "gpt_chat": "GPT (chat)", "gpt6_luna": "GPT-6 Luna", "gpt6_1_terra": "GPT-6.1 Terra", "gpt6_1_sol": "GPT-6.1 Sol"}
MEASURES = [("agree", "Percent agreement"), ("kripp", "Krippendorff's α (nominal)")]

INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
COLOR = "#257de0"   # one series: every comparison in the same hue


def label(raters: list[str], all_raters: set[str]) -> str:
    if len(raters) == 2:
        return f"{NAMES.get(raters[0], raters[0])} vs {NAMES.get(raters[1], raters[1])}"
    if set(raters) == all_raters:
        return f"All {len(raters)} raters"
    return " + ".join(NAMES.get(r, r) for r in raters)


def order_key(raters: list[str]) -> tuple:
    # pairs first in rater order (human vs ..., GPT (chat) vs ..., Luna vs Terra), then larger sets
    order = list(NAMES)
    return (len(raters), [order.index(r) if r in order else len(order) for r in raters])


def main() -> None:
    df = pd.read_csv(RUN / "reliability_alpha.csv")
    df["rater_list"] = df["raters"].str.split(" + ", regex=False)
    df = df.iloc[sorted(range(len(df)), key=lambda i: order_key(df["rater_list"].iloc[i]))].reset_index(drop=True)
    thr = yaml.safe_load((ROOT / "config.yaml").read_text()).get("reliability", {})
    n = int(df["n_units"].max())
    est = {"kripp": "kripp_alpha_nominal", "agree": "percent_agreement"}
    lo = min(df[f"{m}_ci95_low"].min() for m, _ in MEASURES)
    xmin = max(-1.0, (lo // 0.1) * 0.1 - 0.05) if lo < 0.95 else 0.9

    plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_2,
                         "xtick.color": INK_2, "ytick.color": INK, "text.color": INK})
    fig, axes = plt.subplots(1, len(MEASURES), figsize=(10, 0.36 * len(df) + 1.6), sharey=True)

    for ax, (m, mlabel) in zip(axes, MEASURES):
        for y, row in df.iterrows():
            ax.plot([row[f"{m}_ci95_low"], row[f"{m}_ci95_high"]], [y, y], color=COLOR, lw=1.6,
                    solid_capstyle="round", zorder=2)
            ax.plot(row[est[m]], y, "o", ms=6.5, color=COLOR, mec=SURFACE, mew=1.2, zorder=3)
        if m == "kripp":
            for t in (thr.get("tentative", 0.667), thr.get("acceptable", 0.8)):
                ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
        ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
        ax.set_axisbelow(True)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_ylim(len(df) - 0.5, -0.5)
        ax.set_xlim(xmin, 1.0)
        if m == "agree":
            ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.set_title(mlabel, fontsize=10, color=INK, loc="left")
    all_raters = set().union(*df["rater_list"])
    axes[0].set_yticks(range(len(df)), [label(r, all_raters) for r in df["rater_list"]])

    handles = [Line2D([], [], color=COLOR, marker="o", lw=1.6, ms=6.5, mec=SURFACE, label="Estimate and 95% CI"),
               Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)),
                      label=f"Krippendorff thresholds ({thr.get('tentative', 0.667):.3f} / {thr.get('acceptable', 0.8):.3f})")]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, -0.0), handlelength=2.2)
    fig.suptitle(f"Screening reliability, pilot {n} articles: estimate with bootstrap 95% CI", x=0.01, ha="left",
                 fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    for ext in ("png", "pdf"):
        p = RUN / f"reliability_alpha.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        print(f"-> {p}")


if __name__ == "__main__":
    main()
