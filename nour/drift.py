from __future__ import annotations

import math

import numpy as np
import pandas as pd


def psi(reference, current, n_bins: int = 10, eps: float = 1e-4) -> float:
    ref = np.asarray(reference, dtype=float).ravel()
    cur = np.asarray(current, dtype=float).ravel()

    ref = ref[~np.isnan(ref)]
    cur = cur[~np.isnan(cur)]

    if len(ref) == 0 or len(cur) == 0:
        raise ValueError("reference and current must be non-empty after dropping NaNs")

    edges = np.unique(np.quantile(ref, np.linspace(0, 1, n_bins + 1))[1:-1])
    num_bins = len(edges) + 1

    ref_bins = np.searchsorted(edges, ref, side="right")
    cur_bins = np.searchsorted(edges, cur, side="right")

    r = np.maximum(np.bincount(ref_bins, minlength=num_bins) / len(ref), eps)
    c = np.maximum(np.bincount(cur_bins, minlength=num_bins) / len(cur), eps)

    return float(np.sum((c - r) * np.log(c / r)))


def categorical_psi(reference, current, eps: float = 1e-4) -> float:
    ref_vals = [str(x) for x in reference if not pd.isna(x)]
    cur_vals = [str(x) for x in current if not pd.isna(x)]

    if len(ref_vals) == 0 or len(cur_vals) == 0:
        raise ValueError("reference and current must be non-empty after dropping missing values")

    ref_counts: dict[str, int] = {}
    for v in ref_vals:
        ref_counts[v] = ref_counts.get(v, 0) + 1

    cur_counts: dict[str, int] = {}
    for v in cur_vals:
        cur_counts[v] = cur_counts.get(v, 0) + 1

    categories = set(ref_counts) | set(cur_counts)
    n_ref = len(ref_vals)
    n_cur = len(cur_vals)

    total = 0.0
    for cat in categories:
        r = max(ref_counts.get(cat, 0) / n_ref, eps)
        c = max(cur_counts.get(cat, 0) / n_cur, eps)
        total += (c - r) * math.log(c / r)

    return float(total)


def drift_report(
    ref_df: pd.DataFrame,
    cur_df: pd.DataFrame,
    numeric: list[str],
    categorical: list[str],
    threshold: float = 0.2,
) -> dict:
    columns: dict[str, dict] = {}
    drifted_columns: list[str] = []

    for col in numeric:
        col_psi = psi(ref_df[col], cur_df[col])
        miss_ref = float(ref_df[col].isna().mean()) if len(ref_df) > 0 else 0.0
        miss_cur = float(cur_df[col].isna().mean()) if len(cur_df) > 0 else 0.0
        drifted = bool(col_psi >= threshold or round(abs(miss_cur - miss_ref), 12) >= 0.1)
        columns[col] = {
            "psi": col_psi,
            "missing_rate_ref": miss_ref,
            "missing_rate_cur": miss_cur,
            "drifted": drifted,
        }
        if drifted:
            drifted_columns.append(col)

    for col in categorical:
        col_psi = categorical_psi(ref_df[col], cur_df[col])
        miss_ref = float(ref_df[col].isna().mean()) if len(ref_df) > 0 else 0.0
        miss_cur = float(cur_df[col].isna().mean()) if len(cur_df) > 0 else 0.0
        drifted = bool(col_psi >= threshold or round(abs(miss_cur - miss_ref), 12) >= 0.1)
        columns[col] = {
            "psi": col_psi,
            "missing_rate_ref": miss_ref,
            "missing_rate_cur": miss_cur,
            "drifted": drifted,
        }
        if drifted:
            drifted_columns.append(col)

    drifted_columns.sort()
    return {
        "columns": columns,
        "drifted_columns": drifted_columns,
    }