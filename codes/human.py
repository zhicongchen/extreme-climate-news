"""Validation samples and Excel coding sheets for human coders."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .task import Task


def stratified_sample(
    df: pd.DataFrame,
    n: int,
    strata: Sequence[str],
    seed: int = 2026,
    exclude_ids: Optional[set] = None,
    min_per_stratum: int = 1,
) -> pd.DataFrame:
    """Proportional stratified random sample (largest-remainder allocation)."""
    pool = df[~df["article_id"].isin(exclude_ids or set())].copy()
    strata = [s for s in strata if s in pool.columns]
    if n >= len(pool):
        return pool.sample(frac=1, random_state=seed)
    if not strata:
        return pool.sample(n=n, random_state=seed)
    groups = pool.groupby(strata, dropna=False)
    sizes = groups.size()
    quota = sizes / sizes.sum() * n
    alloc = np.floor(quota).astype(int).clip(lower=min(min_per_stratum, 1))
    alloc = np.minimum(alloc, sizes)
    # distribute the remainder to the largest fractional parts
    rest = n - alloc.sum()
    order = (quota - np.floor(quota)).sort_values(ascending=False).index
    i = 0
    while rest > 0 and i < 10 * len(order):
        k = order[i % len(order)]
        if alloc[k] < sizes[k]:
            alloc[k] += 1
            rest -= 1
        i += 1
    while rest < 0:  # min_per_stratum overshoot: trim largest strata
        k = alloc.idxmax()
        alloc[k] -= 1
        rest += 1
    def k_(key):  # groupby on a 1-element list yields 1-tuples
        return key[0] if isinstance(key, tuple) and len(strata) == 1 else key

    parts = [g.sample(n=int(alloc[k_(key)]), random_state=seed) for key, g in groups if alloc[k_(key)] > 0]
    return pd.concat(parts).sample(frac=1, random_state=seed).reset_index(drop=True)


HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
VAR_FILLS = ["FFF2CC", "E2EFDA"]


def write_template(task: Task, sample: pd.DataFrame, path: Path, coder: str = "") -> None:
    """Excel sheet with one row per article and one column (or one 0/1 column
    per category) per variable, with drop-down validation."""
    wb = Workbook()
    ws = wb.active
    ws.title = "coding"
    ren = task.data_cfg.get("rename") or {}
    meta = [ren.get(c, c) for c in task.data_cfg.get("meta", [])]
    meta_cols = ["article_id"] + [c for c in meta if c in sample.columns] + ["headline", "text"]
    var_cols: list[tuple[str, object]] = []
    for v in (x for x in task.coded_variables if x.human):
        for c in v.columns:
            var_cols.append((c, v))
    cols = meta_cols + [c for c, _ in var_cols] + ["coder", "notes"]
    ws.append(cols)
    for _, r in sample.iterrows():
        ws.append([("" if pd.isna(r.get(c)) else str(r.get(c))) for c in meta_cols] + [None] * len(var_cols) + [coder, None])

    n = len(sample) + 1
    for j, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=j)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top", text_rotation=0)
        cell.fill = HEADER_FILL
    ws.row_dimensions[1].height = 60
    widths = {"article_id": 12, "headline": 30, "text": 80}
    for j, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(j)].width = widths.get(c, 14)
    for row in ws.iter_rows(min_row=2, max_row=n, min_col=cols.index("text") + 1, max_col=cols.index("text") + 1):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(row=2, column=cols.index("text") + 2)

    # data validation + colour bands per variable
    yesno = DataValidation(type="list", formula1='"1,0"', allow_blank=True)
    yesno.error = "Enter 1 (present) or 0 (absent)"
    ws.add_data_validation(yesno)
    lists_ws = wb.create_sheet("lists")
    for vi, v in enumerate(x for x in task.coded_variables if x.human):
        fill = PatternFill("solid", fgColor=VAR_FILLS[vi % 2])
        for c in v.columns:
            j = cols.index(c) + 1
            ws.cell(row=1, column=j).fill = fill
            rng = f"{get_column_letter(j)}2:{get_column_letter(j)}{n}"
            if v.type == "multi":
                yesno.add(rng)
            elif v.type == "single":
                lc = get_column_letter(vi + 1)
                lists_ws.cell(row=1, column=vi + 1, value=v.id)
                for k, lbl in enumerate(v.labels, 2):
                    lists_ws.cell(row=k, column=vi + 1, value=lbl)
                dv = DataValidation(type="list", formula1=f"=lists!${lc}$2:${lc}${len(v.labels) + 1}", allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(rng)
            elif v.type == "count":
                dv = DataValidation(type="whole", operator="greaterThanOrEqual", formula1="0", allow_blank=True)
                ws.add_data_validation(dv)
                dv.add(rng)
    lists_ws.sheet_state = "hidden"

    # codebook + instructions sheets
    ins = wb.create_sheet("instructions", 0)
    for line in [
        f"Human coding sheet — task {task.name} (prompt v{task.version}, codebook v{task.codebook.get('version')})",
        f"Coder: {coder}",
        "",
        "1. Code every article independently, without looking at LLM output or other coders' sheets.",
        "2. Single-response variables: choose one label from the drop-down.",
        "3. Multiple-response variables: one column per category; enter 1 if the category applies, 0 (or leave blank) if not.",
        "   Leave ALL columns of a variable blank only if you did not code that variable.",
        "4. Count variables: enter a whole number (0 if none).",
        "5. Use the 'notes' column for borderline cases.",
        "6. Do not edit article_id or column headers. See the 'codebook' sheet for definitions.",
    ]:
        ins.append([line])
    ins.column_dimensions["A"].width = 120

    cb = wb.create_sheet("codebook", 1)
    cb.append(["variable", "column(s)", "format", "question", "category", "definition", "rules"])
    for c in cb[1]:
        c.font = Font(bold=True)
        c.fill = HEADER_FILL
    for v in (x for x in task.coded_variables if x.human):
        rules = "\n".join(v.rules)
        if v.categories:
            for i, cat in enumerate(v.categories):
                cb.append([v.id if i == 0 else "", (v.column(cat.label) if v.type == "multi" else v.id),
                           v.type if i == 0 else "", v.question if i == 0 else "", cat.label, cat.definition or "",
                           rules if i == 0 else ""])
        else:
            cb.append([v.id, v.id, v.type, v.question, "", "", rules])
    for col, w in zip("ABCDEFG", (24, 40, 8, 50, 28, 60, 60)):
        cb.column_dimensions[col].width = w
    for row in cb.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    path.parent.mkdir(parents=True, exist_ok=True)
    wb.active = wb.sheetnames.index("coding")
    wb.save(path)
