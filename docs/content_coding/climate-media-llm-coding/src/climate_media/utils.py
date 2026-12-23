"""Small shared helpers for missing-value and native-type handling."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def is_empty(value: Any) -> bool:
    """True only for truly empty cells (None, NaN, empty string) — not whitespace."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return isinstance(value, str) and value == ""


def is_missing(value: Any) -> bool:
    """True for empty or whitespace-only values."""
    if is_empty(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def to_native(value: Any) -> Any:
    """Convert pandas/numpy scalars to plain Python values (None for missing)."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    return value
