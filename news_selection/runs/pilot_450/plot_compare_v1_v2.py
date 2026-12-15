#!/usr/bin/env python3
"""Figures for the screening prompt comparison, v1 (docs-based) vs v2 (criterion checklist).

    python news_selection/runs/pilot_450/plot_compare_v1_v2.py      (from the repository root)

Run compare_v1_v2.py first. Reads, from this folder:
    compare_v1_v2.csv         agreement with the human by group and rater
    merged_results.csv        v1 decisions of the three models on the 450 pilot
    v2_<model>/coded.csv      v2 decisions, decision rule and case clarity
    v2_review_cases.csv       tentative pattern of each v2 disagreement with the human
and the comparison subset news_selection/samples/pilot_450_v2_check/ids.csv. Writes:
    compare_v1_v2_agreement.png/.pdf    (a) agreement with the human by group and rater;
                                         (b) same model, prompt changed: article-level change v1 -> v2
    compare_v2_diagnostics.png/.pdf     (a) rule that decided each v2 disagreement;
                                         (b) Borderline rate among v2 agreements and disagreements;
                                         (c) tentative pattern of the v2 Include / human Exclude cases
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

HERE = Path(__file__).resolve().parent             # news_selection/runs/pilot_450/
ROOT = HERE.parents[2]                              # repository root
IDS = ROOT / "news_selection" / "samples" / "pilot_450_v2_check" / "ids.csv"
MODEL = "gpt6_1_terra"                              # the model run with both prompt versions

INK, INK_2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
V1, V2 = "#257de0", "#f47230"                      # prompt version identity (validated pair)
G_DIS, G_SPLIT = "#6a4ce2", "#00b894"              # subset groups in the diagnostics figure (validated pair)
BOTH_OK, NEITHER = "#d4d4d4", "#7a7a7a"
NAMES = {"gpt6_luna": "GPT-6 Luna", "gpt6_1_terra": "GPT-6.1 Terra", "gpt6_1_sol": "GPT-6.1 Sol"}
GROUPS = [("control", "Control\n(v1 models agreed with human)"),
          ("disagreement", "Disagreement\n(v1 models agreed, human differed)"),
          ("split", "Split\n(v1 models disagreed)"),
          ("all", "All 145")]


def style(ax, grid_axis="x"):
    ax.grid(axis=grid_axis, color=GRID, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)


def rater_label(r: str) -> str:
    v, m = r.split(" ", 1)
    return f"{v}  {NAMES.get(m, m)}"


def fig_agreement(cmp: pd.DataFrame, sub: pd.DataFrame, merged: pd.DataFrame, v2: pd.DataFrame) -> None:
    raters = list(dict.fromkeys(cmp["rater"]))
    fig = plt.figure(figsize=(11, 5.6))
    gs = fig.add_gridspec(2, 4, height_ratios=[1.25, 1], hspace=0.75, wspace=0.12)

    # (a) agreement with the human, small multiples by group
    for j, (g, gl) in enumerate(GROUPS):
        ax = fig.add_subplot(gs[0, j])
        d = cmp[cmp["group"] == g].set_index("rater").reindex(raters)
        y = range(len(raters))
        colors = [V2 if r.startswith("v2") else V1 for r in raters]
        ax.barh(list(y), d["agree_with_human"], height=0.62, color=colors, edgecolor=SURFACE, lw=2, zorder=2)
        for yi, val in zip(y, d["agree_with_human"]):
            ax.text(val + 0.02, yi, f"{val:.2f}", va="center", fontsize=8, color=INK)
        ax.set_xlim(0, 1.18)
        ax.set_xticks([0, 0.5, 1])
        ax.set_ylim(len(raters) - 0.5, -0.5)
        ax.set_yticks(list(y), [rater_label(r) for r in raters] if j == 0 else [""] * len(raters))
        n = int(d["n"].iloc[0])
        ax.set_title(f"{gl}\nn = {n}", fontsize=8.5, color=INK, loc="left")
        if g == "all":
            for yi, (a, r) in enumerate(zip(d["kripp_alpha"], raters)):
                ax.text(1.17, yi, f"α {a:.2f}", va="center", ha="right", fontsize=7.5, color=INK_2)
        style(ax)
    fig.text(0.01, 0.97, "(a) Agreement with the human decision (share of articles)", fontsize=10.5, color=INK)

    # (b) same model, only the prompt changed: article-level change
    s = sub.set_index("article_id")
    s["v1"] = merged.set_index("article_id")[f"{MODEL}_label"].reindex(s.index)
    s["v2"] = v2["decision"].reindex(s.index)
    ok1, ok2 = s["v1"] == s["human"], s["v2"] == s["human"]
    s["change"] = "Neither agrees"
    s.loc[ok1 & ok2, "change"] = "Both agree"
    s.loc[ok1 & ~ok2, "change"] = "Only v1 agrees"
    s.loc[~ok1 & ok2, "change"] = "Only v2 agrees"
    cats = [("Both agree", BOTH_OK), ("Only v1 agrees", V1), ("Only v2 agrees", V2), ("Neither agrees", NEITHER)]
    ax = fig.add_subplot(gs[1, :])
    rows = [g for g, _ in GROUPS[:3]]
    tab = pd.crosstab(s["group"], s["change"]).reindex(index=rows, columns=[c for c, _ in cats], fill_value=0)
    left = pd.Series(0, index=rows)
    for c, col in cats:
        ax.barh(rows, tab[c], left=left, height=0.58, color=col, edgecolor=SURFACE, lw=2, zorder=2)
        for i, g in enumerate(rows):
            v = int(tab.loc[g, c])
            if v >= 2:
                ax.text(left[g] + v / 2, i, str(v), ha="center", va="center", fontsize=8,
                        color=SURFACE if c == "Neither agrees" else INK)
        left = left + tab[c]
    ax.set_yticks(range(len(rows)), [gl.split("\n")[0] for g, gl in GROUPS[:3]])
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_xlabel("Articles", color=INK_2, fontsize=8.5)
    style(ax)
    ax.legend(handles=[Patch(color=col, label=c) for c, col in cats], loc="lower center", ncol=4, frameon=False,
              fontsize=8.5, bbox_to_anchor=(0.5, -0.62))
    ax.set_title(f"(b) Same model ({NAMES[MODEL]}), only the prompt changed: agreement with the human, v1 → v2",
                 fontsize=10.5, color=INK, loc="left", x=-0.105, pad=10)
    fig.legend(handles=[Patch(color=V1, label="v1: docs-based prompt"), Patch(color=V2, label="v2: criterion checklist")],
               loc="upper right", ncol=2, frameon=False, fontsize=8.5, bbox_to_anchor=(0.99, 0.995))
    save(fig, "compare_v1_v2_agreement")


def fig_diagnostics(sub: pd.DataFrame, v2: pd.DataFrame, review: pd.DataFrame) -> None:
    s = sub.set_index("article_id").join(v2[["decision", "decision_rule", "case_clarity"]], how="inner")
    s["agree"] = s["decision"] == s["human"]
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0), gridspec_kw={"width_ratios": [1, 0.9, 1], "wspace": 0.75})

    # (a) rule behind each disagreement
    ax = axes[0]
    wrong = s[~s["agree"]]
    rules = ["Include", "E2", "E3", "E4", "E5"]
    rule_lab = {"Include": "Include\n(no exclusion fired)", "E2": "E2 forecast/notice", "E3": "E3 incidental",
                "E4": "E4 outside region", "E5": "E5 no weather cause"}
    tab = pd.crosstab(wrong["decision_rule"], wrong["group"]).reindex(index=rules, columns=["disagreement", "split"],
                                                                     fill_value=0)
    left = pd.Series(0, index=rules)
    for g, col in (("disagreement", G_DIS), ("split", G_SPLIT)):
        ax.barh(rules, tab[g], left=left, height=0.6, color=col, edgecolor=SURFACE, lw=2, zorder=2)
        left = left + tab[g]
    for i, r in enumerate(rules):
        ax.text(left[r] + 0.6, i, str(int(left[r])), va="center", fontsize=8, color=INK)
    ax.set_yticks(range(len(rules)), [rule_lab[r] for r in rules], fontsize=8)
    ax.set_ylim(len(rules) - 0.5, -0.5)
    ax.set_xlim(0, left.max() * 1.15)
    ax.set_xlabel("v2 disagreements with the human", color=INK_2, fontsize=8.5)
    ax.set_title("(a) Rule that decided each\nv2 disagreement\n", fontsize=10, color=INK, loc="left")
    ax.legend(handles=[Patch(color=G_DIS, label="Disagreement group"), Patch(color=G_SPLIT, label="Split group")],
              loc="center right", frameon=False, fontsize=8, bbox_to_anchor=(1.0, 0.3))
    style(ax)

    # (b) Borderline rate among agreements and disagreements
    ax = axes[1]
    groups = ["control", "disagreement", "split"]
    x = range(len(groups))
    for k, (flag, col, lab) in enumerate(((True, BOTH_OK, "v2 agrees with human"),
                                          (False, NEITHER, "v2 disagrees"))):
        vals, ns = [], []
        for g in groups:
            d = s[(s["group"] == g) & (s["agree"] == flag)]
            ns.append(len(d))
            vals.append((d["case_clarity"] == "Borderline").mean() if len(d) else float("nan"))
        xs = [i + (k - 0.5) * 0.36 for i in x]
        ax.bar(xs, [0 if pd.isna(v) else v for v in vals], width=0.34, color=col, edgecolor=SURFACE, lw=2,
               zorder=2, label=lab)
        for xi, v, n in zip(xs, vals, ns):
            ax.text(xi, (0 if pd.isna(v) else v) + 0.02, "–" if pd.isna(v) else f"{v:.2f}\n({n})",
                    ha="center", va="bottom", fontsize=7, color=INK, linespacing=1.0)
    ax.set_xticks(list(x), ["Control", "Disagree-\nment", "Split"], fontsize=8.5)
    ax.set_ylim(0, 1.15)
    ax.set_yticks([0, 0.5, 1])
    ax.set_ylabel("Share flagged Borderline", color=INK_2, fontsize=8.5)
    ax.set_title("(b) Borderline flag by\nagreement with the human\n", fontsize=10, color=INK, loc="left")
    ax.legend(loc="upper center", frameon=False, fontsize=7.8, ncol=1, bbox_to_anchor=(0.5, -0.13))
    ax.text(0.0, -0.36, "Bar labels: share (number of articles)", transform=ax.transAxes, fontsize=7, color=INK_2)
    style(ax, "y")
    ax.spines["left"].set_visible(False)

    # (c) tentative pattern of v2 Include vs human Exclude (disagreement group)
    ax = axes[2]
    r = review[(review["group"] == "disagreement") & (review["decision"] == "Include")]
    pc = r["tentative_pattern"].value_counts()
    ax.barh(range(len(pc)), pc.values, height=0.6, color=G_DIS, edgecolor=SURFACE, lw=2, zorder=2)
    for i, v in enumerate(pc.values):
        ax.text(v + 0.2, i, str(v), va="center", fontsize=8, color=INK)
    import textwrap
    wrap = {p: textwrap.fill(p, 24) for p in pc.index}
    ax.set_yticks(range(len(pc)), [wrap[p] for p in pc.index], fontsize=8)
    ax.set_ylim(len(pc) - 0.5, -0.5)
    ax.set_xlim(0, pc.max() * 1.2)
    ax.set_xticks(range(0, int(pc.max() * 1.2) + 1, 2))
    ax.set_xlabel("Articles", color=INK_2, fontsize=8.5)
    ax.set_title(f"(c) v2 Include, human Exclude:\ntentative pattern ({len(r)} articles,\ndisagreement group)",
                 fontsize=10, color=INK, loc="left")
    style(ax)
    save(fig, "compare_v2_diagnostics")


def save(fig, stem: str) -> None:
    for ext in ("png", "pdf"):
        p = HERE / f"{stem}.{ext}"
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        print(f"-> {p}")
    plt.close(fig)


def main() -> None:
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": INK_2,
                         "xtick.color": INK_2, "ytick.color": INK, "text.color": INK})
    cmp = pd.read_csv(HERE / "compare_v1_v2.csv")
    sub = pd.read_csv(IDS)
    merged = pd.read_csv(HERE / "merged_results.csv", encoding="utf-8-sig")
    v2 = pd.read_csv(HERE / f"v2_{MODEL}" / "coded.csv").set_index("article_id")
    review = pd.read_csv(HERE / "v2_review_cases.csv", encoding="utf-8-sig")
    fig_agreement(cmp, sub, merged, v2)
    fig_diagnostics(sub, v2, review)


if __name__ == "__main__":
    main()
