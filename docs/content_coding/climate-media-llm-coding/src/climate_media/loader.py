"""Loaders for the supported source file formats."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .config import FieldMapping, resolve_column_map

SUPPORTED_FORMATS = {".csv", ".xlsx", ".xls", ".parquet"}


class LoaderError(ValueError):
    """Raised when a source file cannot be read."""


@dataclass
class LoadedData:
    df: pd.DataFrame
    source_path: Path
    fmt: str
    column_map: dict[str, str]


def load_source(path: str | Path, field_mapping: FieldMapping) -> LoadedData:
    """Read a source file and resolve its field mapping.

    CSV files are read verbatim (``dtype=str`` + ``keep_default_na=False``) so
    identifiers with leading zeros and cells literally containing ``"NA"`` are
    preserved. Excel files are read with native dtypes but without NA-string
    inference; empty cells surface as NaN and are treated as missing.
    """
    path = Path(path)
    if not path.exists():
        raise LoaderError(f"Source file not found: {path}")

    fmt = path.suffix.lower()
    if fmt not in SUPPORTED_FORMATS:
        raise LoaderError(
            f"Unsupported format {fmt!r}. Supported: {sorted(SUPPORTED_FORMATS)}"
        )

    if fmt == ".csv":
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    elif fmt in {".xlsx", ".xls"}:
        df = pd.read_excel(path, keep_default_na=False)
    elif fmt == ".parquet":
        try:
            df = pd.read_parquet(path)
        except ImportError as exc:  # pragma: no cover - depends on optional extra
            raise LoaderError(
                "Reading .parquet requires 'pyarrow'. Install it (pip install '.[parquet]') "
                "or use a .csv/.xlsx source."
            ) from exc
    else:  # pragma: no cover - guarded above
        raise LoaderError(f"Unsupported format: {fmt}")

    columns = [str(c) for c in df.columns]
    column_map = resolve_column_map(columns, field_mapping)
    return LoadedData(df=df, source_path=path, fmt=fmt, column_map=column_map)
