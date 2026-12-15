"""Article loading and conversion between JSON results and the flat
"wide" coding table shared by LLM output and human coding sheets.

Wide format (one row per article):
    article_id
    <var>                single / count / text variables
    <var>__<Category>    multi-response variables, one 0/1 column per category
"""

from __future__ import annotations

import json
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


def load_coding(task: Task, path: str | Path, run: Optional[int] = None) -> tuple[pd.DataFrame, list[str]]:
    """Read a coding file into the canonical wide table.

    Accepts: results.jsonl (LLM), coded*.csv (LLM), human coding .xlsx/.csv.
    Returns (table indexed by article_id, list of problems found).
    Blank cells mean "not coded" (missing), not "absent".
    """
    path = Path(path)
    problems: list[str] = []
    if path.suffix == ".jsonl":
        recs = read_jsonl(path)
        if run is not None:
            recs = [r for r in recs if r.get("run", 1) == run]
        df = records_to_wide(task, recs)
    elif path.suffix.lower().startswith(".xls"):
        xl = pd.ExcelFile(path)
        df = pd.read_excel(xl, sheet_name="coding" if "coding" in xl.sheet_names else 0)
    else:
        df = pd.read_csv(path)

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
