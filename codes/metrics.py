"""Agreement / reliability statistics (numpy only, no extra dependencies).

Nominal data: percent agreement, Cohen's kappa, Krippendorff's alpha,
Gwet's AC1, precision / recall / F1.
Count data:   Krippendorff's alpha (interval / ratio), ICC(2,1) absolute
agreement, Pearson & Spearman r, mean absolute error, exact / +-1 agreement.

Missing values (NaN / None) are dropped pairwise; Krippendorff's alpha
handles them natively.
"""

from __future__ import annotations

from typing import Callable, Optional, Sequence

import numpy as np
import pandas as pd


def _isna(x) -> bool:
    return x is None or (isinstance(x, float) and np.isnan(x)) or (x is pd.NA)


def paired(a: Sequence, b: Sequence) -> tuple[np.ndarray, np.ndarray]:
    a = np.asarray(a, dtype=object)
    b = np.asarray(b, dtype=object)
    keep = np.array([not (_isna(x) or _isna(y)) for x, y in zip(a, b)], dtype=bool)
    return a[keep], b[keep]


# ---------------------------------------------------------------------------
# Nominal, two coders
# ---------------------------------------------------------------------------

def percent_agreement(a, b) -> float:
    a, b = paired(a, b)
    return float(np.mean(a == b)) if len(a) else np.nan


def cohen_kappa(a, b) -> float:
    a, b = paired(a, b)
    n = len(a)
    if n == 0:
        return np.nan
    cats = sorted(set(a) | set(b), key=str)
    po = float(np.mean(a == b))
    pa = np.array([np.mean(a == c) for c in cats])
    pb = np.array([np.mean(b == c) for c in cats])
    pe = float(np.sum(pa * pb))
    if np.isclose(pe, 1.0):
        return np.nan          # both coders used one identical category: kappa undefined
    return (po - pe) / (1 - pe)


def gwet_ac1(a, b, categories: Optional[Sequence] = None) -> float:
    """Gwet's AC1 — robust to the 'kappa paradox' with rare categories."""
    a, b = paired(a, b)
    n = len(a)
    if n == 0:
        return np.nan
    cats = list(categories) if categories is not None else sorted(set(a) | set(b), key=str)
    q = len(cats)
    if q < 2:
        return np.nan
    po = float(np.mean(a == b))
    pi = np.array([(np.mean(a == c) + np.mean(b == c)) / 2 for c in cats])
    pe = float(np.sum(pi * (1 - pi)) / (q - 1))
    return (po - pe) / (1 - pe) if not np.isclose(pe, 1.0) else np.nan


def binary_prf(ref, pred) -> dict:
    """Precision / recall / F1 of `pred` against `ref` for 0/1 data."""
    r, p = paired(ref, pred)
    r = r.astype(float)
    p = p.astype(float)
    tp = float(np.sum((r == 1) & (p == 1)))
    fp = float(np.sum((r == 0) & (p == 1)))
    fn = float(np.sum((r == 1) & (p == 0)))
    prec = tp / (tp + fp) if tp + fp else np.nan
    rec = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * prec * rec / (prec + rec) if (tp + fp) and (tp + fn) and (prec + rec) else (np.nan if not (tp + fp + fn) else 0.0)
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1}


def confusion(a, b, labels: Sequence) -> pd.DataFrame:
    a, b = paired(a, b)
    m = pd.DataFrame(0, index=list(labels), columns=list(labels))
    for x, y in zip(a, b):
        if x not in m.index:
            m.loc[x] = 0
        if y not in m.columns:
            m[y] = 0
        m.loc[x, y] += 1
    return m


# ---------------------------------------------------------------------------
# Krippendorff's alpha, any number of coders
# ---------------------------------------------------------------------------

def krippendorff_alpha(data: Sequence[Sequence], level: str = "nominal") -> float:
    """`data`: coders x units (NaN/None = missing). level: nominal|ordinal|interval|ratio.

    For ordinal data the values must be sortable (numbers or ranked codes).
    """
    data = [list(row) for row in data]
    n_units = len(data[0]) if data else 0
    # values pairable within each unit
    units = []
    for j in range(n_units):
        vals = [row[j] for row in data if not _isna(row[j])]
        if len(vals) >= 2:
            units.append(vals)
    if not units:
        return np.nan
    if level == "nominal":
        cats = sorted({v for u in units for v in u}, key=str)
    else:
        cats = sorted({float(v) for u in units for v in u})
        units = [[float(v) for v in u] for u in units]
    if len(cats) < 2:
        return np.nan          # no variation at all: alpha is undefined
    index = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    o = np.zeros((k, k))
    for u in units:
        m = len(u)
        ids = [index[v] for v in u]
        cnt = np.bincount(ids, minlength=k).astype(float)
        o += (np.outer(cnt, cnt) - np.diag(cnt)) / (m - 1)
    n_c = o.sum(axis=1)
    n = n_c.sum()

    vals = np.array(cats, dtype=object)
    if level == "nominal":
        delta = 1.0 - np.eye(k)
    elif level == "interval":
        v = vals.astype(float)
        delta = (v[:, None] - v[None, :]) ** 2
    elif level == "ratio":
        v = vals.astype(float)
        s = v[:, None] + v[None, :]
        with np.errstate(divide="ignore", invalid="ignore"):
            delta = np.where(s == 0, 0.0, ((v[:, None] - v[None, :]) / s) ** 2)
    elif level == "ordinal":
        cum = np.cumsum(n_c)
        delta = np.zeros((k, k))
        for g in range(k):
            for h in range(k):
                lo, hi = min(g, h), max(g, h)
                delta[g, h] = (cum[hi] - (cum[lo - 1] if lo > 0 else 0) - (n_c[g] + n_c[h]) / 2) ** 2
    else:
        raise ValueError(level)

    d_o = float(np.sum(o * delta)) / n
    d_e = float(np.sum(np.outer(n_c, n_c) * delta)) / (n * (n - 1))
    if d_e == 0:
        return np.nan
    return 1.0 - d_o / d_e


# ---------------------------------------------------------------------------
# Count / interval data, two coders
# ---------------------------------------------------------------------------

def icc_2_1(a, b) -> float:
    """ICC(2,1): two-way random effects, absolute agreement, single rater."""
    a, b = paired(a, b)
    x = np.column_stack([a.astype(float), b.astype(float)])
    n, k = x.shape
    if n < 2:
        return np.nan
    gm = x.mean()
    ssr = k * np.sum((x.mean(axis=1) - gm) ** 2)
    ssc = n * np.sum((x.mean(axis=0) - gm) ** 2)
    sst = np.sum((x - gm) ** 2)
    sse = sst - ssr - ssc
    msr, msc, mse = ssr / (n - 1), ssc / (k - 1), sse / ((n - 1) * (k - 1))
    denom = msr + (k - 1) * mse + k * (msc - mse) / n
    return float((msr - mse) / denom) if denom else np.nan


def count_stats(a, b) -> dict:
    a, b = paired(a, b)
    x, y = a.astype(float), b.astype(float)
    n = len(x)
    if n == 0:
        return {}
    pear = float(np.corrcoef(x, y)[0, 1]) if n > 2 and x.std() and y.std() else np.nan
    rx, ry = pd.Series(x).rank().values, pd.Series(y).rank().values
    spear = float(np.corrcoef(rx, ry)[0, 1]) if n > 2 and rx.std() and ry.std() else np.nan
    return {
        "mean_a": float(x.mean()),
        "mean_b": float(y.mean()),
        "mae": float(np.mean(np.abs(x - y))),
        "exact_agreement": float(np.mean(x == y)),
        "within1_agreement": float(np.mean(np.abs(x - y) <= 1)),
        "pearson_r": pear,
        "spearman_rho": spear,
        "icc_2_1": icc_2_1(x, y),
    }


# ---------------------------------------------------------------------------
# Set agreement for multiple-response variables
# ---------------------------------------------------------------------------

def set_agreement(sets_a: Sequence[Optional[set]], sets_b: Sequence[Optional[set]]) -> dict:
    pairs = [(x, y) for x, y in zip(sets_a, sets_b) if x is not None and y is not None]
    if not pairs:
        return {}
    exact = np.mean([x == y for x, y in pairs])
    jac = np.mean([len(x & y) / len(x | y) if (x | y) else 1.0 for x, y in pairs])
    return {"exact_match": float(exact), "mean_jaccard": float(jac)}


# ---------------------------------------------------------------------------
# Bootstrap
# ---------------------------------------------------------------------------

def bootstrap_ci(stat: Callable, a, b, n_boot: int = 1000, seed: int = 42, alpha: float = 0.05) -> tuple[float, float]:
    """Percentile CI by resampling units (pairs) with replacement."""
    a, b = paired(a, b)
    n = len(a)
    if n < 5 or n_boot <= 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        v = stat(a[i], b[i])
        if not np.isnan(v):
            vals.append(v)
    if len(vals) < n_boot * 0.5:
        return (np.nan, np.nan)
    return (float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2)))


def kripp_pair(a, b, level: str = "nominal") -> float:
    """Krippendorff's alpha for two coders (pairwise-complete units), vectorised.

    Equivalent to krippendorff_alpha([a, b], level) but fast enough for
    bootstrapping.
    """
    a, b = paired(a, b)
    if len(a) == 0:
        return np.nan
    allv = np.concatenate([a, b])
    if level == "nominal":
        cats, inv = np.unique(allv.astype(str), return_inverse=True)
        ia, ib = inv[: len(a)], inv[len(a):]
    else:
        cats, inv = np.unique(allv.astype(float), return_inverse=True)
        ia, ib = inv[: len(a)], inv[len(a):]
    k = len(cats)
    if k < 2:
        return np.nan
    n_c = np.bincount(inv, minlength=k).astype(float)
    n = n_c.sum()
    if level == "nominal":
        delta = 1.0 - np.eye(k)
    elif level == "interval":
        v = cats.astype(float)
        delta = (v[:, None] - v[None, :]) ** 2
    elif level == "ratio":
        v = cats.astype(float)
        s = v[:, None] + v[None, :]
        with np.errstate(divide="ignore", invalid="ignore"):
            delta = np.where(s == 0, 0.0, ((v[:, None] - v[None, :]) / s) ** 2)
    elif level == "ordinal":
        cum = np.concatenate([[0.0], np.cumsum(n_c)])
        g = np.arange(k)
        lo, hi = np.minimum.outer(g, g), np.maximum.outer(g, g)
        delta = (cum[hi + 1] - cum[lo] - (n_c[:, None] + n_c[None, :]) / 2) ** 2
    else:
        raise ValueError(level)
    d_o = float(np.mean(delta[ia, ib]))           # each unit contributes 2 ordered pairs / n = 2N
    d_e = float(np.sum(np.outer(n_c, n_c) * delta)) / (n * (n - 1))
    return 1.0 - d_o / d_e if d_e else np.nan


def cronbach_alpha(*raters) -> float:
    """Cronbach's alpha with raters as items: k/(k-1) * (1 - sum var_rater / var_sum).
    Numeric codes; units missing for any rater are dropped. Measures consistency, not exact agreement."""
    x = np.vstack([np.asarray(r, dtype=float).ravel() for r in raters])
    x = x[:, ~np.isnan(x).any(axis=0)]
    k = x.shape[0]
    if k < 2 or x.shape[1] < 2:
        return np.nan
    total = x.sum(axis=0).var(ddof=1)
    if total == 0:
        return np.nan
    return float(k / (k - 1) * (1 - x.var(axis=1, ddof=1).sum() / total))


def bootstrap_idx(stat_idx: Callable[[np.ndarray], float], n: int, n_boot: int = 1000, seed: int = 42,
                  alpha: float = 0.05) -> tuple[float, float]:
    """Percentile CI where `stat_idx(indices)` recomputes the statistic on resampled units."""
    if n < 5 or n_boot <= 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    vals = [stat_idx(rng.integers(0, n, n)) for _ in range(n_boot)]
    vals = [v for v in vals if not np.isnan(v)]
    if len(vals) < n_boot * 0.5:
        return (np.nan, np.nan)
    return (float(np.quantile(vals, alpha / 2)), float(np.quantile(vals, 1 - alpha / 2)))
