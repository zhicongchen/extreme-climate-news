"""Figures for a `reliability` report (runs/<task>/run_<N>/analysis/reliability_<version>/).

    variable_agreement.png/.pdf   agreement of each coder with the reference, per variable:
                                  percent agreement and Krippendorff's alpha, each with its
                                  bootstrap 95% CI.
    category_agreement.png/.pdf   every categorical variable, per category (one yes/no decision
                                  per article): percent agreement and Krippendorff's alpha.

Static images, so no hover layer: values are on the axes and the legend; every coder has its
own marker shape as well as its colour (colour is never the only cue).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import TABLEAU_COLORS  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import MultipleLocator, PercentFormatter  # noqa: E402

from .task import Task  # noqa: E402

# matplotlib's Tableau palette. Not its first three in order: tab:orange and tab:green are
# nearly identical under protanopia (CVD dE 0.7). blue / orange / red passes every check of
# the colorblind validator on white (worst all-pairs CVD dE 16.8); tab:orange is below 3:1
# contrast, so marker shapes + legend carry identity too.
SERIES = [TABLEAU_COLORS[k] for k in ("tab:blue", "tab:orange", "tab:red")]
MARKERS = ["o", "s", "^"]
INK, INK_2, GRID, SURFACE, REF_INK = "#191919", "#666666", "#e6e6e6", "#ffffff", "#191919"
NAMES = {"luna": "GPT-6 Luna", "terra": "GPT-6.1 Terra", "sol": "GPT-6.1 Sol",
         "gpt6_luna": "GPT-6 Luna", "gpt6_1_terra": "GPT-6.1 Terra", "gpt6_1_sol": "GPT-6.1 Sol"}


def _name(c: str) -> str:
    return NAMES.get(c, c.replace("_", " "))


def _llm_vs_human(ref: str, others: list[str]) -> bool:
    """True when every compared coder is an LLM and the reference is not."""
    return ref not in NAMES and all(c in NAMES for c in others)


def _var_label(task: Task, vid: str) -> str:
    try:
        v = task.var(vid)
    except KeyError:
        return vid
    lab = re.sub(r"\s*\(.*?\)\s*", "", v.label).strip()
    return f"Q{v.number} {lab}" if v.number else lab


def _style(ax) -> None:
    ax.grid(axis="x", color=GRID, lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", colors=INK_2)


def _meta(vdir: Path) -> dict:
    try:
        r = pd.read_excel(vdir / "reliability_report.xlsx", sheet_name="README")
        return dict(zip(r["item"], r["value"]))
    except Exception:
        return {}


def plot_reliability(task: Task, vdir: Path, thresholds: Optional[dict] = None, title: str = "") -> list[Path]:
    vdir = Path(vdir)
    vs = pd.read_csv(vdir / "variable_summary.csv")
    meta = _meta(vdir)
    ref = meta.get("reference")
    if not isinstance(ref, str) or not ref:
        ref = vs["coder_a"].iloc[0]
    others = list(dict.fromkeys(vs.loc[vs["coder_a"] == ref, "coder_b"]))[: len(SERIES)]
    th = thresholds or {"acceptable": 0.8, "tentative": 0.667}
    title = title or vdir.parent.name
    plt.rcParams.update({"font.size": 9, "text.color": INK, "axes.labelcolor": INK_2})
    out = [*_variable_figure(task, vs, ref, others, th, vdir, title)]
    cs_path = vdir / "category_summary.csv"
    if cs_path.exists():
        out += _category_figure(task, pd.read_csv(cs_path), ref, others, th, vdir, title)
    for old in ("category_prevalence.png", "category_prevalence.pdf"):   # replaced by category_agreement
        (vdir / old).unlink(missing_ok=True)
    return out


def _n_label(ns: pd.Series) -> str:
    return f"{int(ns.min())}" if ns.min() == ns.max() else f"{int(ns.min())}–{int(ns.max())}"


def _variable_figure(task, vs, ref, others, th, vdir, title) -> list[Path]:
    order = [v.id for v in task.coded_variables if v.id in set(vs["variable"])]
    labels = [_var_label(task, v) for v in order]
    llm_vs_human = _llm_vs_human(ref, others)
    ref_label = "human coder" if llm_vs_human else ref
    k = len(others)
    off = (np.arange(k) - (k - 1) / 2) * 0.22
    panels = [("percent_agreement", "agree_ci", "Percent agreement (95% CI)",
               "% of identical decisions, model vs " + ref_label if llm_vs_human else "% of identical decisions vs " + ref_label),
              ("kripp_alpha", "alpha_ci", "Krippendorff's α (95% CI)",
               "Krippendorff's α vs " + ref_label + "  (1 = perfect agreement, 0 = chance level)")]
    panels = [p for p in panels if p[0] in vs.columns]

    fig, axes = plt.subplots(1, len(panels), figsize=(11.5, 0.42 * len(order) + 2.1), sharey=True, squeeze=False)
    axes = axes[0]
    for ax, (metric, ci, ttl, xlabel) in zip(axes, panels):
        lo_all = []
        for j, c in enumerate(others):
            d = vs[(vs["coder_a"] == ref) & (vs["coder_b"] == c)].set_index("variable")
            for y, vid in enumerate(order):
                if vid not in d.index or pd.isna(d.at[vid, metric]):
                    continue
                yy = y + off[j]
                lo_c, hi_c = (d.at[vid, f"{ci}_{s}"] if f"{ci}_{s}" in d else np.nan for s in ("low", "high"))
                if not pd.isna(lo_c):
                    ax.plot([lo_c, hi_c], [yy, yy], color=SERIES[j], lw=1.4, solid_capstyle="round", alpha=0.75, zorder=2)
                    lo_all.append(lo_c)
                lo_all.append(d.at[vid, metric])
                ax.plot(d.at[vid, metric], yy, MARKERS[j], ms=7, color=SERIES[j], mec=SURFACE, mew=1.2, zorder=3)
        if metric == "kripp_alpha":
            for t in (th["tentative"], th["acceptable"]):
                ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
        lo = min(lo_all) if lo_all else 0
        ax.set_xlim(max(-0.2, np.floor(lo * 10) / 10 - 0.05), 1.0)
        if metric == "percent_agreement":
            ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        for y in range(len(order) - 1):
            ax.axhline(y + 0.5, color=GRID, lw=0.5, zorder=0)
        _style(ax)
        ax.set_ylim(len(order) - 0.5, -0.5)
        ax.set_title(ttl, fontsize=10, loc="left", color=INK)
        ax.set_xlabel(xlabel, fontsize=8.5, color=INK_2, labelpad=6)
    axes[0].set_yticks(range(len(order)), labels)

    n = _n_label(vs.loc[vs["coder_a"] == ref, "n"])
    handles = [Line2D([], [], color=SERIES[j], marker=MARKERS[j], lw=1.4, ms=7, mec=SURFACE,
                      label=f"{_name(c)} vs {ref_label}") for j, c in enumerate(others)]
    handles.append(Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)),
                          label=f"Krippendorff thresholds {th['tentative']:.3f} / {th['acceptable']:.3f}"))
    fig.legend(handles=handles, loc="lower center", ncol=min(len(handles), 3), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.0))
    if llm_vs_human:
        head = f"Agreement between LLMs and the human coder, by variable (n = {n} articles)"
    else:
        head = f"Agreement with {ref}, by variable ({title}, n = {n} articles)"
    fig.suptitle(head, x=0.01, ha="left", fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    return _save(fig, vdir / "variable_agreement")


def _category_figure(task, cs, ref, others, th, vdir, title) -> list[Path]:
    cs = cs[cs["pair"].str.startswith(f"{ref} vs ")].copy()
    cs["coder_b"] = cs["pair"].str.split(" vs ").str[1]
    vids = [v.id for v in task.coded_variables if v.type in ("single", "multi") and v.id in set(cs["variable"])]
    if not vids:
        return []
    llm_vs_human = _llm_vs_human(ref, others)
    ref_label = "human coder" if llm_vs_human else ref
    metrics = ("percent_agreement", "kripp_alpha")
    blocks = []
    for vid in vids:
        d = cs[cs["variable"] == vid]
        used = (d.groupby("category")[["prevalence_a", "prevalence_b"]].max().max(axis=1) > 0)
        cats = [c.label for c in task.var(vid).categories if c.label in used.index and used[c.label]]
        blocks.append((vid, cats, {m: d.pivot(index="category", columns="coder_b", values=m) for m in metrics}))
    ncol = 2                                                        # variables per row; two panels each
    off = (np.arange(len(others)) - (len(others) - 1) / 2) * 0.24   # stagger models so equal values stay visible
    rows = [blocks[i:i + ncol] for i in range(0, len(blocks), ncol)]
    hrows = [max(max(len(b[1]), 1) for b in r) for r in rows]
    xmin = {}
    for m, floor in zip(metrics, (0.0, -1.0)):
        vals = [x for _, cats, t in blocks for x in t[m].loc[cats].to_numpy().ravel() if not pd.isna(x)]
        xmin[m] = max(floor, np.floor(min(vals) * 10) / 10 - 0.05) if vals else 0.0
    height = 0.24 * sum(hrows) + 0.95 * len(rows) + 1.6
    fig = plt.figure(figsize=(12.5, height))
    outer = fig.add_gridspec(len(rows), ncol, height_ratios=[h + 1.6 for h in hrows], left=0.15, right=0.985,
                             top=1 - 1.1 / height, bottom=0.95 / height, wspace=0.52, hspace=0.32)
    for ri, r in enumerate(rows):
        for ci, (vid, cats, tables) in enumerate(r):
            axes = outer[ri, ci].subgridspec(1, 2, wspace=0.09).subplots(sharey=True)
            for ax, m in zip(axes, metrics):
                base = xmin[m] if m == "percent_agreement" else 0.0
                for y, cat in enumerate(cats):
                    for j, c in enumerate(others):
                        x = tables[m].at[cat, c] if c in tables[m].columns else np.nan
                        if pd.isna(x):                              # alpha is undefined when neither coder used it
                            continue
                        ax.plot([base, x], [y + off[j]] * 2, color=SERIES[j], lw=1, alpha=0.35, zorder=1)
                        ax.plot(x, y + off[j], MARKERS[j], ms=5.5, color=SERIES[j], mec=SURFACE, mew=0.8, zorder=3,
                                clip_on=False)
                ax.set_ylim(len(cats) - 0.5, -0.5)
                ax.set_xlim(xmin[m], 1.0)
                _style(ax)
                ax.tick_params(axis="x", labelsize=8)
                if m == "percent_agreement":
                    ax.xaxis.set_major_locator(MultipleLocator(0.2))
                    ax.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
                else:
                    ax.xaxis.set_major_locator(MultipleLocator(0.2))
                    ax.axvline(0, color=INK_2, lw=0.6, zorder=1)
                    for t in (th["tentative"], th["acceptable"]):
                        ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
                ax.set_title("% agreement" if m == "percent_agreement" else "Krippendorff's α",
                             fontsize=8.5, loc="left", color=INK_2, pad=4)
            axes[0].set_yticks(range(len(cats)), cats, fontsize=8.5)
            kind = "multiple response" if task.var(vid).type == "multi" else "single choice"
            axes[0].annotate(f"{_var_label(task, vid)}  ({kind})", xy=(0, 1), xycoords="axes fraction",
                             xytext=(0, 19), textcoords="offset points", fontsize=10, color=INK)
    handles = [Line2D([], [], color=SERIES[j], marker=MARKERS[j], lw=0, ms=6, mec=SURFACE, label=f"{_name(c)} vs {ref_label}")
               for j, c in enumerate(others)]
    handles.append(Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)),
                          label=f"Krippendorff thresholds {th['tentative']:.3f} / {th['acceptable']:.3f}"))
    fig.legend(handles=handles, loc="lower center", ncol=len(handles), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.0))
    head = "Per-category agreement with the human coder" if llm_vs_human else f"Per-category agreement with {ref} ({title})"
    fig.suptitle(f"{head}\n"
                 "Agreement = both coders chose the category, or both did not. Categories nobody used are omitted;\n"
                 "α has no marker where neither the coder nor the model used the category (undefined)",
                 x=0.01, y=1.0, va="top", ha="left", fontsize=11, color=INK)
    return _save(fig, vdir / "category_agreement")


def _save(fig, stem: Path) -> list[Path]:
    paths = []
    for ext in ("png", "pdf"):
        p = stem.with_suffix(f".{ext}")
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        paths.append(p)
    plt.close(fig)
    return paths
