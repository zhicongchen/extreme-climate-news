"""Draw paper/workflow.png — overview of the news selection + content analysis workflow.

    python paper/plot_workflow.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).with_name("workflow.png")

INK = "#1a1a1a"
MUTED = "#595959"
C = {  # (fill, edge) — greyscale; each stage one step darker: input → A → B → outputs
    "start": ("#ffffff", "#7f7f7f"),
    "claude": ("#ebebeb", "#5a5a5a"),
    "openai": ("#cfcfcf", "#333333"),
    "output": ("#a8a8a8", "#1a1a1a"),
}

fig, ax = plt.subplots(figsize=(16, 6.2))
ax.set_xlim(0, 160)
ax.set_ylim(28.5, 90.5)
ax.axis("off")


def box(x, y, w, h, kind, title=None, body=None, tsize=12, bsize=9, lw=1.8, tag=None):
    face, edge = C[kind]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=face, ec=edge, lw=lw))
    top = y + h - 1.4
    if title:
        ax.text(x + 1.4, top, title, ha="left", va="top", fontsize=tsize, fontweight="bold", color=edge)
        top -= 3.9
    if tag:  # which model runs this step
        ax.text(x + 1.4, top + 0.4, tag, ha="left", va="top", fontsize=9.5, fontweight="bold", color=edge)
        top -= 3.4
    if body:
        ax.text(x + 1.4, top, body, ha="left", va="top", fontsize=bsize, color=INK, linespacing=1.45)


def arrow(p, q, color=INK, lw=2.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=17, color=color, lw=lw, shrinkA=1, shrinkB=1))


def band(y0, y1, text, color):
    ax.add_patch(FancyBboxPatch((1, y0), 158, y1 - y0, boxstyle="round,pad=0,rounding_size=1.2",
                                fc="#f7f7f7", ec="#d9d9d9", lw=1.0, zorder=0))
    ax.text(2.4, y1 - 1.7, text, fontsize=10, color=color, fontweight="bold", va="center")


# ---------------------------------------------------------------- title
ax.text(2, 89, "News selection and content analysis workflow", fontsize=17, fontweight="bold", color=INK, va="top")
ax.text(2, 84.6, "Extreme-weather news in Hong Kong, Macao and Shenzhen (9 newspapers)",
        fontsize=10.5, color=MUTED, va="top")

# ---------------------------------------------------------------- grid
# five columns on one baseline; prompts sit directly above the run they feed
COLS = {"start": (2, 21), "ns": (27.5, 38), "sel": (70, 20.5), "ca": (95, 38), "res": (137.5, 20.5)}
X = {k: v[0] for k, v in COLS.items()}
W = {k: v[1] for k, v in COLS.items()}

# ---------------------------------------------------------------- step A: build prompts (from existing ones)
PY, PH = 60, 16
band(58, 80, "STEP A  ·  BUILD PROMPTS", C["claude"][1])
box(X["ns"], PY, W["ns"], PH, "claude", "① Prompt for news selection",
    "based on  docs/news_selection/\n"
    "  • Article_Screening_Criteria.md\n"
    "  • Formal_News_Screening_Prompt.md\n"
    "  • Human_AI_Screening_Disagreements.xlsx", tsize=11, bsize=8.8)
box(X["ca"], PY, W["ca"], PH, "claude", "② Prompt for content analysis",
    "based on  docs/content_coding/\n"
    "  • Codebook Draft.docx\n"
    "  • climate-media-llm-coding/\n"
    "     codebook, prompt template,\n"
    "     output schema", tsize=11, bsize=8.8)

# ---------------------------------------------------------------- step B: run (OpenAI API)
RY, RH = 31.5, 19.5
MID = RY + RH / 2
band(30, 55, "STEP B  ·  RUN WITH THE OPENAI API", C["openai"][1])

box(X["start"], RY, W["start"], RH, "start", "START",
    "rawdata/\nMerged_Deduplicated_\n9Newspapers_v2.3_\nProvisional.xlsx", tsize=11, bsize=8.8, lw=2.2)
box(X["ns"], RY, W["ns"], RH, "openai", "③ Run news selection",
    "each article + prompt ①\n→ include / exclude + reason\n\npython run.py code --task news_selection",
    tsize=11, bsize=8.8, tag="with the OpenAI API")
box(X["sel"], RY, W["sel"], RH, "output", "Selected news",
    "runs/news_selection/\nrun_<N>/prompts/\nselected articles\n(decision = include)", tsize=11, bsize=8.8)
box(X["ca"], RY, W["ca"], RH, "openai", "④ Run content analysis",
    "each selected article + prompt ②\n→ codes per variable + rationale\n\npython run.py code --task content_coding",
    tsize=11, bsize=8.8, tag="with the OpenAI API")
box(X["res"], RY, W["res"], RH, "output", "Coding results",
    "runs/content_coding/\nrun_<N>/prompts/\nresults.jsonl\ncoded.csv", tsize=11, bsize=8.8)

# prompts feed their runs
for k in ("ns", "ca"):
    cx = X[k] + W[k] / 2
    arrow((cx, PY), (cx, RY + RH), color=C["claude"][1])
# main data flow along the baseline
order = ["start", "ns", "sel", "ca", "res"]
for a, b in zip(order, order[1:]):
    arrow((X[a] + W[a], MID), (X[b], MID), lw=2.4)

fig.savefig(OUT, dpi=170, bbox_inches="tight", facecolor="white")
print(OUT)
