#!/usr/bin/env python3
"""Figure for the content-coding prompt comparison, v1 (codebook v4) vs v2 (codebook v5).

    python runs/content_coding/run_230/analysis/compare_v1_v2/plot_compare_v1_v2.py      (from the repository root)

Run compare_v1_v2.py first; reads compare_v1_v2.csv from this folder and writes
compare_v1_v2_agreement.png/.pdf, one column per model:
    (a) Krippendorff's alpha with the human coder, with prompt v1 and with prompt v2, per variable;
    (b) the paired difference in alpha, v2 - v1 (bootstrap 95% CI over the same articles). Intervals
        that exclude zero are drawn in black, the others in gray.
Both codebooks are mapped to shared categories first (see compare_v1_v2.py). Colors follow the
news-selection comparison figures.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FuncFormatter, MultipleLocator  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, INK_2, INK_3, GRID, SURFACE = "#191919", "#666666", "#a3a3a3", "#e6e6e6", "#ffffff"
V1, V2 = "#257de0", "#f47230"                      # prompt identity, as in news selection
MODELS = {"luna": "GPT-6 Luna", "terra": "GPT-6.1 Terra", "sol": "GPT-6.1 Sol"}
LABELS = {"weather_event": "Q1 Weather event", "issue_frame": "Q2 Issue frame",
          "climate_change_linkage": "Q3 Climate change linkage", "political_actor_mentions": "Q4 Political actor mentions",
          "policy_document_mentions": "Q5 Policy document mentions", "news_sources": "Q6 News sources",
          "affected_groups": "Q7 Affected groups", "impact_domains": "Q8 Impact domains",
          "risk_severity": "Q9 Risk severity", "response_type": "Q10 Response type",
          "response_efficacy": "Q11 Response efficacy", "news_tone": "Q12 News tone"}


def apa3(x: float) -> str:
    return ("+" if x > 0 else "−") + f"{abs(x):.3f}".replace("0.", ".", 1)


def main() -> None:
    df = pd.read_csv(HERE / "compare_v1_v2.csv").set_index(["model", "variable"])
    assert len(df) == len(MODELS) * len(LABELS), "compare_v1_v2.csv is incomplete"
    plt.rcParams.update({"font.size": 9, "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK, "text.color": INK})
    fig, axes = plt.subplots(2, 3, figsize=(11.5, 10), sharex="row", sharey=True, gridspec_kw={"wspace": 0.08, "hspace": 0.42})

    for col, (m, name) in enumerate(MODELS.items()):
        a, d = axes[0, col], axes[1, col]
        for y, v in enumerate(LABELS):
            r = df.loc[(m, v)]
            # v1 slightly above v2, so that nearly equal values do not hide each other
            a.plot([r.alpha_v1, r.alpha_v2], [y - 0.15, y + 0.15], color=INK_3, lw=1.4, zorder=2)
            a.plot(r.alpha_v1, y - 0.15, "o", ms=7, color=V1, mec=SURFACE, mew=1.2, zorder=3)
            a.plot(r.alpha_v2, y + 0.15, "s", ms=6, color=V2, mec=SURFACE, mew=1.2, zorder=4)
            clear = r.delta_ci_low > 0 or r.delta_ci_high < 0
            c = INK if clear else INK_3
            d.plot([r.delta_ci_low, r.delta_ci_high], [y, y], color=c, lw=1.6, solid_capstyle="round", zorder=2)
            d.plot(r.delta, y, "o", ms=6.5, color=c, mec=SURFACE, mew=1.2, zorder=3)
            if clear:                                    # label only the changes the CI supports
                d.annotate(apa3(r.delta), (r.delta, y), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=8, zorder=4,
                           bbox=dict(boxstyle="square,pad=0.1", fc=SURFACE, ec="none"))
        for t in (0.667, 0.8):
            a.axvline(t, color=INK_2, lw=0.9, ls=(0, (4, 3)), zorder=1)
        d.axvline(0, color=INK_2, lw=1, zorder=1)
        a.set_title(name, fontsize=10.5, loc="left", color=INK)
        d.set_title(name, fontsize=10.5, loc="left", color=INK)
        a.set_xlabel("Krippendorff's α with the human coder")
        d.set_xlabel("Change in α, v2 − v1 (paired 95% CI)")
        for ax in (a, d):
            ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
            ax.set_axisbelow(True)
            for side in ("top", "right", "left"):
                ax.spines[side].set_visible(False)
            ax.spines["bottom"].set_color(GRID)
            ax.tick_params(axis="y", length=0)
    axes[0, 0].set_yticks(range(len(LABELS)), LABELS.values())
    axes[0, 0].set_ylim(len(LABELS) - 0.4, -0.7)
    axes[0, 0].set_xlim(0.35, 0.9)
    axes[0, 0].xaxis.set_major_locator(MultipleLocator(0.1))
    axes[1, 0].xaxis.set_major_locator(MultipleLocator(0.2))
    axes[1, 0].xaxis.set_major_formatter(FuncFormatter(lambda x, _: "0" if abs(x) < 1e-9 else f"{x:+.1f}".replace("-", "−")))

    left = axes[0, 0].get_position().x0
    top, mid = axes[0, 0].get_position().y1, axes[1, 0].get_position().y1
    n = df.n
    fig.text(0.02, top + 0.045, f"(a) Agreement with the human coder, by variable (n = {n.min()}–{n.max()} articles)", fontsize=11.5)
    fig.text(0.02, mid + 0.04, "(b) Change from prompt v1 to prompt v2 (right of 0 = better with v2)", fontsize=11.5)
    dot = lambda mk, c, s: Line2D([], [], marker=mk, color="none", mfc=c, mec=SURFACE, ms=s)  # noqa: E731
    fig.legend([dot("o", V1, 9), dot("s", V2, 8), Line2D([], [], color=INK_2, lw=0.9, ls=(0, (4, 3))),
                Line2D([], [], color=INK, lw=1.6, marker="o", ms=6), Line2D([], [], color=INK_3, lw=1.6, marker="o", ms=6)],
               ["Prompt v1 (codebook v4)", "Prompt v2 (codebook v5)", "α = .667 / .800", "95% CI excludes 0", "95% CI includes 0"],
               loc="lower left", bbox_to_anchor=(left - 0.01, 0.0), ncol=5, frameon=False, fontsize=8.5, columnspacing=1.6)
    for ext in ("png", "pdf"):
        fig.savefig(HERE / f"compare_v1_v2_agreement.{ext}", dpi=220, bbox_inches="tight", facecolor=SURFACE)
        print("->", HERE / f"compare_v1_v2_agreement.{ext}")


if __name__ == "__main__":
    main()
