#!/usr/bin/env python3
"""Figure for the screening prompt comparison, v1 (docs-based) vs v2 (criterion checklist).

    python news_selection/runs/pilot_450/plot_compare_v1_v2.py      (from the repository root)

Run compare_v1_v2.py first; reads compare_v1_v2.csv from this folder and writes
compare_v1_v2_agreement.png/.pdf:
    (a) Krippendorff's alpha between the human coder and each model, with prompt v1 and with
        prompt v2 (bootstrap 95% CI), on the same 450 articles; the earlier AI screening is a
        reference point (it has no v2);
    (b) the disagreements behind those values, by direction (model Include / human Exclude,
        model Exclude / human Include), with v1 and with v2.
Only rater-vs-human comparisons are shown; models are not compared with each other.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = Path(__file__).resolve().parent             # news_selection/runs/pilot_450/
INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
V1, V2, REF = "#257de0", "#f47230", "#7a7a7a"      # prompt identity (validated pair) + reference gray
OVER, UNDER = "#6a4ce2", "#00b894"                 # disagreement direction (validated pair)
MODELS = ["GPT-6 Luna", "GPT-6.1 Terra", "GPT-6.1 Sol"]
CHAT = "GPT (chat), earlier AI screening"


LABEL_BOX = dict(boxstyle="square,pad=0.15", fc=SURFACE, ec="none")


def apa(x: float) -> str:
    """Two decimals without the leading zero, as in the text (APA style for alpha)."""
    return f"{x:.2f}".replace("0.", ".", 1)


def style(ax):
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)


def main() -> None:
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_2,
                         "xtick.color": INK_2, "ytick.color": INK, "text.color": INK})
    df = pd.read_csv(HERE / "compare_v1_v2.csv")
    get = lambda r, p: df[(df.rater == r) & (df.prompt == p)].iloc[0]  # noqa: E731
    chat = get(CHAT, "reference")
    n = int(chat["n"])

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 3.9), gridspec_kw={"width_ratios": [1, 1.15], "wspace": 0.42})

    # (a) alpha with the human, v1 -> v2 per model
    rows = ["GPT (chat)"] + MODELS
    for y, r in enumerate(rows):
        if r == "GPT (chat)":
            ax.plot([chat.ci95_low, chat.ci95_high], [y, y], color=REF, lw=1.6, solid_capstyle="round", zorder=2)
            ax.plot(chat.kripp_alpha, y, "D", ms=6.5, color=REF, mec=SURFACE, mew=1.2, zorder=3)
            ax.text(chat.ci95_high + 0.012, y, apa(chat.kripp_alpha), va="center", fontsize=8, color=INK, bbox=LABEL_BOX, zorder=4)
            continue
        a, b = get(r, "v1"), get(r, "v2")
        for off, s, col, mk in ((-0.17, a, V1, "o"), (0.17, b, V2, "s")):
            ax.plot([s.ci95_low, s.ci95_high], [y + off, y + off], color=col, lw=1.6, solid_capstyle="round", zorder=2)
            ax.plot(s.kripp_alpha, y + off, mk, ms=6.5, color=col, mec=SURFACE, mew=1.2, zorder=3)
            ax.text(s.ci95_high + 0.012, y + off, apa(s.kripp_alpha), va="center", fontsize=8, color=INK, bbox=LABEL_BOX, zorder=4)
    for t in (0.667, 0.8):
        ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
    ax.set_yticks(range(len(rows)), ["GPT (chat)\n(earlier AI, reference)"] + MODELS)
    ax.set_ylim(len(rows) - 0.5, -0.6)
    lo = df.ci95_low.min()
    ax.set_xlim(round(lo - 0.05, 1), 0.9)
    ax.set_xlabel("Krippendorff's α with the human coder (95% CI)", fontsize=8.5)
    ax.set_title(f"(a) Agreement with the human, N = {n}", fontsize=10, color=INK, loc="left")
    style(ax)
    ax.legend(handles=[Line2D([], [], color=V1, marker="o", lw=1.6, ms=6.5, mec=SURFACE, label="Prompt v1"),
                       Line2D([], [], color=V2, marker="s", lw=1.6, ms=6.5, mec=SURFACE, label="Prompt v2"),
                       Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)), label="α = .667 / .800")],
              loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=3, frameon=False, fontsize=8)

    # (b) disagreements by direction
    labels, over, under = ["GPT (chat)"], [int(chat.rater_include_human_exclude)], [int(chat.rater_exclude_human_include)]
    for r in MODELS:
        for p in ("v1", "v2"):
            s = get(r, p)
            labels.append(f"{r}  {p}")
            over.append(int(s.rater_include_human_exclude))
            under.append(int(s.rater_exclude_human_include))
    ys = [0] + [1 + i + 0.35 * (i // 2) for i in range(len(labels) - 1)]   # small gap between models
    bx.barh(ys, over, height=0.7, color=OVER, edgecolor=SURFACE, lw=2, zorder=2)
    bx.barh(ys, under, left=over, height=0.7, color=UNDER, edgecolor=SURFACE, lw=2, zorder=2)
    for y, o, u in zip(ys, over, under):
        if o >= 4:
            bx.text(o / 2, y, str(o), ha="center", va="center", fontsize=7.5, color=SURFACE)
        if u >= 4:
            bx.text(o + u / 2, y, str(u), ha="center", va="center", fontsize=7.5, color=INK)
        bx.text(o + u + 1.2, y, str(o + u), va="center", fontsize=8, color=INK)
    bx.set_yticks(ys, labels, fontsize=8)
    bx.set_ylim(max(ys) + 0.6, -0.6)
    bx.set_xlim(0, max(o + u for o, u in zip(over, under)) * 1.12)
    bx.set_xlabel("Articles on which the rater and the human differ", fontsize=8.5)
    bx.set_title("(b) Disagreements with the human, by direction", fontsize=10, color=INK, loc="left")
    style(bx)
    bx.legend(handles=[Patch(color=OVER, label="Rater Include, human Exclude"),
                       Patch(color=UNDER, label="Rater Exclude, human Include")],
              loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=2, frameon=False, fontsize=8)

    for ext in ("png", "pdf"):
        p = HERE / f"compare_v1_v2_agreement.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        print(f"-> {p}")
    plt.close(fig)


if __name__ == "__main__":
    main()
