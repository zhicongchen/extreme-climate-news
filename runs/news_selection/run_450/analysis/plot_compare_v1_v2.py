#!/usr/bin/env python3
"""Figure for the screening prompt comparison, v1 (docs-based) vs v2 (criterion checklist).

    python runs/news_selection/run_450/analysis/plot_compare_v1_v2.py      (from the repository root)

Run compare_v1_v2.py first; reads compare_v1_v2.csv from this folder and writes
compare_v1_v2_agreement.png/.pdf:
    (a) Krippendorff's alpha between the human coder and each model, with prompt v1 and with
        prompt v2 (bootstrap 95% CI), on the same 450 articles; the earlier AI screening is a
        reference point (it has no v2);
    (b) the paired difference in alpha, v2 - v1 (bootstrap 95% CI over the same articles). This is
        the test of a change: the intervals in (a) overlap although the articles are the same;
    (c) the disagreements behind those values, by direction (model Include / human Exclude,
        model Exclude / human Include), with v1 and with v2.
Only rater-vs-human comparisons are shown; models are not compared with each other.
draw() is shared with plot_compare_v1_v3.py, so both figures have the same panels and axis ranges.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = Path(__file__).resolve().parent             # runs/news_selection/run_450/analysis/
INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
V1, V2, REF = "#257de0", "#f47230", "#7a7a7a"      # prompt identity (validated pair) + reference gray
OVER, UNDER = "#6a4ce2", "#00b894"                 # disagreement direction (validated pair)
MODELS = ["GPT-6 Luna", "GPT-6.1 Terra", "GPT-6.1 Sol"]
CHAT = "GPT (chat), earlier AI screening"


LABEL_BOX = dict(boxstyle="square,pad=0.15", fc=SURFACE, ec="none")


def apa3(x: float, sign: bool = False) -> str:
    """Three decimals without the leading zero, as in the research notes."""
    s = f"{abs(x):.3f}".replace("0.", ".", 1)
    return (("+" if x > 0 else "−" if x < 0 else "") if sign else "") + s


def style(ax):
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)


def draw(df: pd.DataFrame, chat: pd.Series, new: str, color: str, v1_label: str, new_label: str) -> None:
    """df: one row per model and prompt ("v1" and `new`; the `new` rows hold delta_alpha); chat: the reference row."""
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_2,
                         "xtick.color": INK_2, "ytick.color": INK, "text.color": INK})
    get = lambda r, p: df[(df.rater == r) & (df.prompt == p)].iloc[0]  # noqa: E731
    n = int(chat["n"])
    assert (df.n == n).all(), "incomplete runs: finish them before drawing the comparison"

    fig, (ax, dx, bx) = plt.subplots(1, 3, figsize=(14.6, 3.9), gridspec_kw={"width_ratios": [1, 0.62, 1.05], "wspace": 0.38})

    # (a) alpha with the human
    def point(y, s, col, mk):
        ax.plot([s.ci95_low, s.ci95_high], [y, y], color=col, lw=1.6, solid_capstyle="round", zorder=2)
        ax.plot(s.kripp_alpha, y, mk, ms=6.5, color=col, mec=SURFACE, mew=1.2, zorder=3)
        ax.text(max(s.ci95_high, 0.8) + 0.008, y, apa3(s.kripp_alpha), va="center", fontsize=8, color=INK, bbox=LABEL_BOX, zorder=4)

    point(0, chat, REF, "D")
    for y, r in enumerate(MODELS, 1):
        point(y - 0.17, get(r, "v1"), V1, "o")
        point(y + 0.17, get(r, new), color, "s")
    for t in (0.667, 0.8):
        ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
    ax.set_yticks(range(len(MODELS) + 1), ["GPT (chat)\n(earlier AI, reference)"] + MODELS)
    ax.set_ylim(len(MODELS) + 0.5, -0.6)
    ax.set_xlim(0.6, 0.875)
    ax.set_xlabel("Krippendorff's α with the human coder (95% CI)", fontsize=8.5)
    ax.set_title(f"(a) Agreement with the human, N = {n}", fontsize=10, color=INK, loc="left")
    style(ax)
    ax.legend(handles=[Line2D([], [], color=V1, marker="o", lw=1.6, ms=6.5, mec=SURFACE, label=v1_label),
                       Line2D([], [], color=color, marker="s", lw=1.6, ms=6.5, mec=SURFACE, label=new_label),
                       Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)), label="α = .667 / .800")],
              loc="upper center", bbox_to_anchor=(0.42, -0.2), ncol=3, frameon=False, fontsize=8, columnspacing=1.4)

    # (b) paired change in alpha
    for y, r in enumerate(MODELS, 1):
        s = get(r, new)
        dx.plot([s.delta_ci95_low, s.delta_ci95_high], [y, y], color=INK, lw=1.6, solid_capstyle="round", zorder=2)
        dx.plot(s.delta_alpha, y, "o", ms=6.5, color=INK, mec=SURFACE, mew=1.2, zorder=3)
        dx.text(s.delta_alpha, y - 0.2, apa3(s.delta_alpha, sign=True), ha="center", va="center", fontsize=8, color=INK, bbox=LABEL_BOX, zorder=2)
    dx.axvline(0, color=INK_2, lw=0.9, zorder=1)
    dx.set_yticks(range(1, len(MODELS) + 1), MODELS)
    dx.set_ylim(len(MODELS) + 0.5, -0.6)
    dx.set_xlim(-0.06, 0.11)
    dx.set_xticks([-0.05, 0, 0.05, 0.1], ["−0.05", "0", "+0.05", "+0.10"])
    dx.set_xlabel(f"Change in α, {new} − v1 (paired 95% CI)", fontsize=8.5)
    dx.set_title(f"(b) Change from v1 to {new}", fontsize=10, color=INK, loc="left")
    dx.text(0.004, -0.38, f"better with {new} →", fontsize=8, color=INK_2, va="center", bbox=LABEL_BOX)
    style(dx)

    # (c) disagreements by direction
    rows = [("GPT (chat)", chat)] + [(f"{r}  {p}", get(r, p)) for r in MODELS for p in ("v1", new)]
    ys = [0] + [1 + i + 0.35 * (i // 2) for i in range(len(rows) - 1)]     # small gap between models
    for y, (_, s) in zip(ys, rows):
        o, u = int(s.rater_include_human_exclude), int(s.rater_exclude_human_include)
        bx.barh(y, o, height=0.7, color=OVER, edgecolor=SURFACE, lw=2, zorder=2)
        bx.barh(y, u, left=o, height=0.7, color=UNDER, edgecolor=SURFACE, lw=2, zorder=2)
        if o >= 4:
            bx.text(o / 2, y, str(o), ha="center", va="center", fontsize=7.5, color=SURFACE)
        if u >= 4:
            bx.text(o + u / 2, y, str(u), ha="center", va="center", fontsize=7.5, color=INK)
        bx.text(o + u + 1.2, y, str(o + u), va="center", fontsize=8, color=INK)
    bx.set_yticks(ys, [name for name, _ in rows], fontsize=8)
    bx.set_ylim(max(ys) + 0.6, -0.6)
    bx.set_xlim(0, 76)
    bx.set_xlabel("Articles on which the rater and the human differ", fontsize=8.5)
    bx.set_title("(c) Disagreements with the human, by direction", fontsize=10, color=INK, loc="left")
    style(bx)
    bx.legend(handles=[Patch(color=OVER, label="Rater Include, human Exclude"),
                       Patch(color=UNDER, label="Rater Exclude, human Include")],
              loc="upper center", bbox_to_anchor=(0.4, -0.2), ncol=2, frameon=False, fontsize=8)

    for ext in ("png", "pdf"):
        p = HERE / f"compare_v1_{new}_agreement.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        print(f"-> {p}")
    plt.close(fig)


def main() -> None:
    df = pd.read_csv(HERE / "compare_v1_v2.csv")
    draw(df[df.rater != CHAT], df[df.rater == CHAT].iloc[0], "v2", V2, "v1 (formal prompt)", "v2 (checklist)")


if __name__ == "__main__":
    main()
