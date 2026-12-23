"""Article loading and conversion between JSON results and the flat
"wide" coding table shared by LLM output and human coding sheets.

Wide format (one row per article):
    article_id
    <var>                single / count / text variables
    <var>__<Category>    multi-response variables, one 0/1 column per category
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd

from .derive import all_codes
from .task import Task, Variable, resolve_path


# ---------------------------------------------------------------------------
# Articles
# ---------------------------------------------------------------------------

def read_table(path: str | Path, sheet=0) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        return pd.read_excel(path, sheet_name=sheet)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def load_articles(task: Task, path: Optional[str] = None) -> pd.DataFrame:
    """Return DataFrame with article_id, headline, text + configured meta columns."""
    dc = task.data_cfg
    src = resolve_path(path or dc["path"])
    sheet = dc.get("sheet", 0) if src.suffix.lower().startswith(".xls") else None
    df = read_table(src, sheet) if sheet is not None else read_table(src)

    need = {dc["id"]: "article_id", dc["headline"]: "headline", dc["text"]: "text"}
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise KeyError(f"Columns {missing} not in {src.name}. Available: {list(df.columns)}")
    meta = [c for c in dc.get("meta", []) if c in df.columns]
    out = df[list(need) + meta].rename(columns={**need, **(dc.get("rename") or {})}).copy()
    out["article_id"] = out["article_id"].astype(str).str.strip()
    out["headline"] = out["headline"].fillna("").astype(str)
    out["text"] = out["text"].fillna("").astype(str)

    dup = out["article_id"][out["article_id"].duplicated()].unique()
    if len(dup):
        raise ValueError(f"Duplicate article ids: {list(dup)[:10]}")
    empty = out.loc[out["text"].str.strip() == "", "article_id"].tolist()
    if empty:
        print(f"[warn] {len(empty)} article(s) have empty text, e.g. {empty[:5]}")
    return out.reset_index(drop=True)


def read_ids(path: str | Path) -> list[str]:
    df = read_table(path)
    col = "article_id" if "article_id" in df.columns else df.columns[0]
    return df[col].astype(str).str.strip().tolist()


# ---------------------------------------------------------------------------
# JSON results -> wide table
# ---------------------------------------------------------------------------

def read_jsonl(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def codes_to_row(task: Task, codes: Optional[dict]) -> dict:
    row: dict = {}
    codes = codes or {}
    for v in task.variables:
        val = codes.get(v.id)
        if v.type == "multi":
            if isinstance(val, list):
                for lbl in v.labels:
                    row[v.column(lbl)] = int(lbl in val)
                row[v.id] = "; ".join(val)
            else:
                for lbl in v.labels:
                    row[v.column(lbl)] = np.nan
                row[v.id] = np.nan
        else:
            row[v.id] = np.nan if val is None else val
    return row


def records_to_wide(task: Task, records: Iterable[dict]) -> pd.DataFrame:
    rows = []
    for r in records:
        out = r.get("output") or {}
        row = {
            "article_id": r["article_id"],
            "run": r.get("run", 1),
            "status": r.get("status"),
            "model": r.get("model"),
            "n_qc_errors": sum(1 for f in r.get("qc", []) if f["severity"] == "error"),
            "n_qc_warnings": sum(1 for f in r.get("qc", []) if f["severity"] == "warning"),
        }
        row.update(codes_to_row(task, all_codes(task, out) if r.get("status") in ("ok", "prefiltered") else None))
        if task.include_uncertainty_flags:
            row["uncertainty_flags"] = "; ".join(out.get("uncertainty_flags") or [])
        if task.include_rationale:
            for vid, txt in (out.get("rationale") or {}).items():
                row[f"rationale__{vid}"] = txt
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Any coding file (LLM csv / human xlsx / results.jsonl) -> canonical table
# ---------------------------------------------------------------------------

TRUE_TOKENS = {"1", "1.0", "x", "y", "yes", "true", "✓", "√", "是"}
FALSE_TOKENS = {"0", "0.0", "n", "no", "false", "否", "-"}


def _norm(s) -> str:
    return " ".join(str(s).strip().split()).lower()


def _parse_binary(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    s = _norm(x)
    if s == "" or s == "nan":
        return np.nan
    if s in TRUE_TOKENS:
        return 1
    if s in FALSE_TOKENS:
        return 0
    raise ValueError(f"not a 0/1 value: {x!r}")


ID_ALIASES = ("article_id", "Global_ID", "global_id", "std_article_id")
_QCOL = re.compile(r"^\s*Q(\d+)\b[^|]*?(?:\|\s*(.+?))?\s*$")


def _question_header(col) -> Optional[tuple[int, Optional[str]]]:
    """'Q6 News Sources | Government' -> (6, 'Government'); 'Q3 Climate Change Linkage' -> (3, None)."""
    m = _QCOL.match(str(col))
    return (int(m.group(1)), m.group(2)) if m else None


def is_question_sheet(df: pd.DataFrame) -> bool:
    """True for a binary human-coding sheet (Global_ID + 'Qn Variable | Category' columns)."""
    return any(c in df.columns for c in ID_ALIASES) and any(_question_header(c) for c in df.columns)


def normalize_question_sheet(task: Task, df: pd.DataFrame, name: str = "") -> tuple[pd.DataFrame, list[str]]:
    """Rename the columns of a binary human-coding workbook to the canonical wide format.

    The workbook (e.g. docs/content_coding/Extreme_Weather_Human_Coding_230_Binary.xlsx, one sheet per
    coder) labels columns by codebook question number:
        Global_ID                               -> article_id
        Q3 Climate Change Linkage               -> climate_change_linkage
        Q6 News Sources | Government            -> news_sources__Government
    Question numbers are matched to codebook.yaml `number`; category labels are matched
    ignoring case and spacing. Unmatched Q columns are reported as problems.
    """
    problems: list[str] = []
    by_num = {v.number: v for v in task.coded_variables if v.number is not None}
    ren: dict[str, str] = {}
    if "article_id" not in df.columns:
        src = next(c for c in ID_ALIASES if c in df.columns)
        ren[src] = "article_id"
    seen: set[str] = set()
    for col in df.columns:
        h = _question_header(col)
        if not h:
            continue
        num, cat = h
        v = by_num.get(num)
        if v is None:
            problems.append(f"{name}: column {col!r} has no codebook variable Q{num}")
            continue
        if v.type == "multi":
            if cat is None:
                problems.append(f"{name}: column {col!r} lacks a '| Category' part for multi-response Q{num}")
                continue
            canon = {_norm(lbl): lbl for lbl in v.labels}
            if _norm(cat) not in canon:
                problems.append(f"{name}: column {col!r}: {cat!r} is not a category of {v.id}")
                continue
            target = v.column(canon[_norm(cat)])
        else:
            if cat is not None:
                problems.append(f"{name}: column {col!r}: Q{num} ({v.id}) is {v.type}, not multi-response")
                continue
            target = v.id
        if target in seen:
            problems.append(f"{name}: column {col!r} duplicates {target}")
            continue
        seen.add(target)
        ren[col] = target
    expected = {c for v in task.coded_variables if v.human for c in v.columns}
    missing = sorted(expected - seen)
    if missing:
        problems.append(f"{name}: no column for {len(missing)} codebook field(s), e.g. {missing[:5]}")
    for c in ("Headline", "Phase"):
        if c in df.columns:
            ren[c] = c.lower()
    return df.rename(columns=ren), problems


def _split_sheet(path: Path) -> tuple[Path, Optional[str]]:
    """'book.xlsx#Coder_A' -> (book.xlsx, 'Coder_A')."""
    s = str(path)
    if "#" in s:
        p, sheet = s.rsplit("#", 1)
        return Path(p), sheet
    return path, None


def read_coding_sheet(path: str | Path) -> pd.DataFrame:
    """Read the coding sheet of a human workbook: `book.xlsx#Sheet`, the 'coding' sheet of a
    `sample` template, or the only sheet that holds codes (ambiguous -> error)."""
    path, sheet = _split_sheet(Path(path))
    xl = pd.ExcelFile(path)
    if sheet is not None:
        if sheet not in xl.sheet_names:
            raise KeyError(f"{path.name}: no sheet {sheet!r}. Sheets: {xl.sheet_names}")
        return pd.read_excel(xl, sheet_name=sheet)
    if "coding" in xl.sheet_names:
        return pd.read_excel(xl, sheet_name="coding")
    sheets = {s: pd.read_excel(xl, sheet_name=s) for s in xl.sheet_names}
    cand = [s for s, d in sheets.items() if is_question_sheet(d)]
    if len(cand) == 1:
        return sheets[cand[0]]
    if len(cand) > 1:
        raise ValueError(f"{path.name} has several coder sheets {cand}; pick one with {path.name}#SHEET")
    return sheets[xl.sheet_names[0]]


def load_coding(task: Task, path: str | Path, run: Optional[int] = None) -> tuple[pd.DataFrame, list[str]]:
    """Read a coding file into the canonical wide table.

    Accepts: results.jsonl (LLM), coded*.csv (LLM), human coding .xlsx/.csv, including the
    binary question-numbered workbook (pick a coder sheet with `book.xlsx#Coder_A`).
    Returns (table indexed by article_id, list of problems found).
    Blank cells mean "not coded" (missing), not "absent". Rows without any code are dropped.
    """
    path = Path(path)
    problems: list[str] = []
    if path.suffix == ".jsonl":
        recs = read_jsonl(path)
        if run is not None:
            recs = [r for r in recs if r.get("run", 1) == run]
        df = records_to_wide(task, recs)
    elif _split_sheet(path)[0].suffix.lower().startswith(".xls"):
        df = read_coding_sheet(path)
    else:
        df = pd.read_csv(path)
    if is_question_sheet(df):
        df, probs = normalize_question_sheet(task, df, path.name)
        problems += probs

    if "run" in df.columns and df["run"].nunique() > 1:
        r = run or int(df["run"].min())
        problems.append(f"{path.name}: several runs found, using run {r}")
        df = df[df["run"] == r]

    if "article_id" not in df.columns:
        raise KeyError(f"{path}: needs an 'article_id' column")
    df = df.copy()
    df["article_id"] = df["article_id"].astype(str).str.strip()
    df = df[df["article_id"].ne("") & df["article_id"].ne("nan")]

    out = pd.DataFrame({"article_id": df["article_id"].values})
    for v in task.coded_variables:
        if v.type == "multi":
            cols = v.columns
            have = [c for c in cols if c in df.columns]
            if not have and v.id in df.columns:          # "A; B" string format
                for lbl in v.labels:
                    out[v.column(lbl)] = df[v.id].map(
                        lambda s, l=lbl: np.nan if pd.isna(s) else int(l in [p.strip() for p in str(s).split(";")])
                    ).values
                continue
            if not have and v.human:
                problems.append(f"{path.name}: no columns for {v.id}")
            for c in cols:
                if c not in df.columns:
                    out[c] = np.nan
                    continue
                vals = []
                for i, x in enumerate(df[c].values):
                    try:
                        vals.append(_parse_binary(x))
                    except ValueError as e:
                        problems.append(f"{path.name} row {i + 2} {c}: {e}")
                        vals.append(np.nan)
                out[c] = vals
            # A row with every category blank = not coded; with some filled, blanks = 0
            block = out[cols]
            any_filled = block.notna().any(axis=1)
            partial = any_filled & block.isna().any(axis=1)
            for aid, k in zip(out.loc[partial, "article_id"], block.loc[partial].isna().sum(axis=1)):
                problems.append(f"{path.name} {aid} {v.id}: {k} of {len(cols)} category cell(s) blank, read as 0")
            out.loc[any_filled, cols] = block.loc[any_filled].fillna(0)
        elif v.type == "single":
            if v.id not in df.columns:
                if v.human:
                    problems.append(f"{path.name}: no column {v.id}")
                out[v.id] = np.nan
                continue
            canon = {_norm(lbl): lbl for lbl in v.labels}
            vals = []
            for i, x in enumerate(df[v.id].values):
                if pd.isna(x) or str(x).strip() == "":
                    vals.append(np.nan)
                elif _norm(x) in canon:
                    vals.append(canon[_norm(x)])
                else:
                    problems.append(f"{path.name} row {i + 2} {v.id}: invalid label {x!r}")
                    vals.append(np.nan)
            out[v.id] = vals
        elif v.type == "count":
            if v.id not in df.columns:
                problems.append(f"{path.name}: no column {v.id}")
                out[v.id] = np.nan
                continue
            num = pd.to_numeric(df[v.id], errors="coerce")
            bad = df[v.id].notna() & num.isna()
            for i in np.where(bad.values)[0]:
                problems.append(f"{path.name} row {i + 2} {v.id}: not a number {df[v.id].values[i]!r}")
            out[v.id] = num.values
    # rows without a single code were not coded (e.g. the uncoded rows of a 230-row coder sheet)
    coded_cols = [c for v in task.coded_variables for c in v.columns if c in out.columns]
    filled = out[coded_cols].notna()
    n_vars = {aid: sum(filled.loc[i, v.columns].any() for v in task.coded_variables if v.human)
              for i, aid in zip(out.index, out["article_id"])}
    total = sum(1 for v in task.coded_variables if v.human)
    for aid, k in n_vars.items():
        if 0 < k < total:
            problems.append(f"{path.name} {aid}: only {k} of {total} variables coded")
    empty = ~filled.any(axis=1)
    if empty.any():
        problems.append(f"{path.name}: dropped {int(empty.sum())} row(s) with no codes")
    keep = ~empty.values
    out, df = out[keep].reset_index(drop=True), df[keep].reset_index(drop=True)
    # keep useful extra columns (rationales, headline) for the disagreement sheet
    for c in df.columns:
        if c.startswith("rationale__") or c in ("headline", "Headline"):
            out[c] = df[c].values
    if out["article_id"].duplicated().any():
        d = out.loc[out["article_id"].duplicated(), "article_id"].tolist()
        problems.append(f"{path.name}: duplicate article_id {d[:5]} (keeping first)")
        out = out.drop_duplicates("article_id")
    return out.set_index("article_id"), problems


def multi_labels(v: Variable, row: pd.Series) -> Optional[list[str]]:
    vals = [row.get(v.column(lbl)) for lbl in v.labels]
    if all(pd.isna(x) for x in vals):
        return None
    return [lbl for lbl, x in zip(v.labels, vals) if x == 1]
