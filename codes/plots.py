"""Figures for a `validate` report (runs/<group>/validation/).

    variable_agreement.png/.pdf   agreement of each coder with the reference, per variable:
                                  Krippendorff's alpha and Cronbach's alpha, each with its
                                  bootstrap 95% CI. A gray diamond marks the mean between the
                                  non-reference coders (e.g. model vs model) for comparison.
    category_agreement.png/.pdf   every categorical variable, per category: % of articles on
                                  which each coder made the same yes/no decision as the reference.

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

from .task import Task  # noqa: E402

# matplotlib's Tableau palette. Not its first three in order: tab:orange and tab:green are
# nearly identical under protanopia (CVD dE 0.7). blue / orange / red passes every check of
# the colorblind validator on white (worst all-pairs CVD dE 16.8); tab:orange is below 3:1
# contrast, so marker shapes + legend carry identity too.
SERIES = [TABLEAU_COLORS[k] for k in ("tab:blue", "tab:orange", "tab:red")]
MARKERS = ["o", "s", "^"]
INK, INK_2, GRID, SURFACE, REF_INK, PEER = "#191919", "#666666", "#e6e6e6", "#ffffff", "#191919", "#9c9c9c"
NAMES = {"luna": "GPT-6 Luna", "terra": "GPT-6.1 Terra", "sol": "GPT-6.1 Sol",
         "gpt6_luna": "GPT-6 Luna", "gpt6_1_terra": "GPT-6.1 Terra", "gpt6_1_sol": "GPT-6.1 Sol"}


def _name(c: str) -> str:
    return NAMES.get(c, c.replace("_", " "))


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


def plot_validation(task: Task, vdir: Path, thresholds: Optional[dict] = None, title: str = "") -> list[Path]:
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
        out += _category_figure(task, pd.read_csv(cs_path), ref, others, vdir, title)
    for old in ("category_prevalence.png", "category_prevalence.pdf"):   # replaced by category_agreement
        (vdir / old).unlink(missing_ok=True)
    return out


def _n_label(ns: pd.Series) -> str:
    return f"{int(ns.min())}" if ns.min() == ns.max() else f"{int(ns.min())}–{int(ns.max())}"


def _variable_figure(task, vs, ref, others, th, vdir, title) -> list[Path]:
    order = [v.id for v in task.coded_variables if v.id in set(vs["variable"])]
    labels = [_var_label(task, v) for v in order]
    peers = vs[~vs["coder_a"].eq(ref) & ~vs["coder_b"].eq(ref)]
    k = len(others)
    off = (np.arange(k) - (k - 1) / 2) * 0.22
    panels = [("kripp_alpha", "alpha_ci", "Krippendorff's α with 95% CI",
               "Krippendorff's α vs " + ref + "  (1 = perfect agreement, 0 = chance level)"),
              ("cronbach_alpha", "cronbach_ci", "Cronbach's α with 95% CI",
               "Cronbach's α vs " + ref + "  (coders as items; 1 = perfectly consistent)")]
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
                lo_c, hi_c = d.at[vid, f"{ci}_low"], d.at[vid, f"{ci}_high"]
                if not pd.isna(lo_c):
                    ax.plot([lo_c, hi_c], [yy, yy], color=SERIES[j], lw=1.4, solid_capstyle="round", alpha=0.75, zorder=2)
                    lo_all.append(lo_c)
                lo_all.append(d.at[vid, metric])
                ax.plot(d.at[vid, metric], yy, MARKERS[j], ms=7, color=SERIES[j], mec=SURFACE, mew=1.2, zorder=3)
        peer = peers.groupby("variable")[metric].mean()
        for y, vid in enumerate(order):
            if vid in peer.index and not pd.isna(peer[vid]):
                ax.plot(peer[vid], y, "D", ms=6, mfc=SURFACE, mec=PEER, mew=1.4, zorder=4)
                lo_all.append(peer[vid])
        if metric == "kripp_alpha":
            for t in (th["tentative"], th["acceptable"]):
                ax.axvline(t, color=INK_2, lw=0.8, ls=(0, (3, 3)), zorder=1)
        lo = min(lo_all) if lo_all else 0
        ax.set_xlim(max(-0.2, np.floor(lo * 10) / 10 - 0.05), 1.0)
        for y in range(len(order) - 1):
            ax.axhline(y + 0.5, color=GRID, lw=0.5, zorder=0)
        _style(ax)
        ax.set_ylim(len(order) - 0.5, -0.5)
        ax.set_title(ttl, fontsize=10, loc="left", color=INK)
        ax.set_xlabel(xlabel, fontsize=8.5, color=INK_2, labelpad=6)
    axes[0].set_yticks(range(len(order)), labels)

    n = _n_label(vs.loc[vs["coder_a"] == ref, "n"])
    handles = [Line2D([], [], color=SERIES[j], marker=MARKERS[j], lw=1.4, ms=7, mec=SURFACE,
                      label=f"{_name(c)} vs {ref}") for j, c in enumerate(others)]
    if len(peers):
        handles.append(Line2D([], [], color=PEER, marker="D", lw=0, ms=6, mfc=SURFACE, mew=1.4,
                              label="Mean between models"))
    handles.append(Line2D([], [], color=INK_2, lw=0.8, ls=(0, (3, 3)),
                          label=f"Krippendorff thresholds {th['tentative']:.3f} / {th['acceptable']:.3f}"))
    fig.legend(handles=handles, loc="lower center", ncol=min(len(handles), 3), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.0))
    fig.suptitle(f"Agreement with {ref} by variable ({title}, n = {n} articles)", x=0.01, ha="left",
                 fontsize=11.5, color=INK)
    fig.tight_layout(rect=(0, 0.1, 1, 1))
    return _save(fig, vdir / "variable_agreement")


def _category_figure(task, cs, ref, others, vdir, title) -> list[Path]:
    cs = cs[cs["pair"].str.startswith(f"{ref} vs ")].copy()
    cs["coder_b"] = cs["pair"].str.split(" vs ").str[1]
    vids = [v.id for v in task.coded_variables if v.type in ("single", "multi") and v.id in set(cs["variable"])]
    if not vids:
        return []
    blocks = []
    for vid in vids:
        d = cs[cs["variable"] == vid]
        used = (d.groupby("category")[["prevalence_a", "prevalence_b"]].max().max(axis=1) > 0)
        agree = d.pivot_table(index="category", columns="coder_b", values="percent_agreement")
        cats = [c.label for c in task.var(vid).categories if c.label in used.index and used[c.label]]
        blocks.append((vid, cats, agree))
    ncol = 2
    off = (np.arange(len(others)) - (len(others) - 1) / 2) * 0.24   # stagger models so equal values stay visible
    rows = [blocks[i:i + ncol] for i in range(0, len(blocks), ncol)]
    hrows = [max(max(len(b[1]), 1) for b in r) for r in rows]
    lo_all = [x for _, cats, a in blocks for c in cats for x in a.loc[c].values if not pd.isna(x)]
    xmin = max(0.0, np.floor(min(lo_all) * 10) / 10 - 0.05) if lo_all else 0.0
    fig, axes = plt.subplots(len(rows), ncol, figsize=(11.5, 0.24 * sum(hrows) + 0.85 * len(rows) + 1.6),
                             gridspec_kw={"height_ratios": hrows}, squeeze=False)
    for ri, r in enumerate(rows):
        for ci in range(ncol):
            ax = axes[ri][ci]
            if ci >= len(r):
                ax.axis("off")
                continue
            vid, cats, agree = r[ci]
            for y, cat in enumerate(cats):
                for j, c in enumerate(others):
                    if c in agree.columns and not pd.isna(agree.at[cat, c]):
                        x = agree.at[cat, c]
                        ax.plot([xmin, x], [y + off[j]] * 2, color=SERIES[j], lw=1, alpha=0.35, zorder=1)
                        ax.plot(x, y + off[j], MARKERS[j], ms=5.5, color=SERIES[j], mec=SURFACE, mew=0.8, zorder=3)
            ax.set_yticks(range(len(cats)), cats, fontsize=8.5)
            ax.set_ylim(len(cats) - 0.5, -0.5)
            ax.set_xlim(xmin, 1.01)
            ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
            _style(ax)
            kind = "multiple response" if task.var(vid).type == "multi" else "single choice"
            ax.set_title(f"{_var_label(task, vid)}  ({kind})", fontsize=10, loc="left", color=INK)
            if ri == len(rows) - 1 or (ri == len(rows) - 2 and len(rows[-1]) <= ci):
                ax.set_xlabel(f"% of articles where the model and {ref} agree",
                              fontsize=8.5, color=INK_2, labelpad=6)
    handles = [Line2D([], [], color=SERIES[j], marker=MARKERS[j], lw=0, ms=6, mec=SURFACE, label=f"{_name(c)} vs {ref}")
               for j, c in enumerate(others)]
    fig.legend(handles=handles, loc="lower center", ncol=len(handles), frameon=False, fontsize=8.5,
               bbox_to_anchor=(0.5, 0.0))
    fig.suptitle(f"Per-category agreement with {ref} ({title})\n"
                 "Agreement = both coders chose the category, or both did not; categories nobody used are omitted",
                 x=0.01, ha="left", fontsize=11, color=INK)
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    return _save(fig, vdir / "category_agreement")


def _save(fig, stem: Path) -> list[Path]:
    paths = []
    for ext in ("png", "pdf"):
        p = stem.with_suffix(f".{ext}")
        fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=SURFACE)
        paths.append(p)
    plt.close(fig)
    return paths
