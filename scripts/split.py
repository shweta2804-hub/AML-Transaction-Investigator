"""Phase 2 chronological (time-based) splitting.

IMPORTANT DATA LIMITATION (reported, not silently worked around):
The HI-Small dataset is heavily front-loaded — 99.9% of transactions occur
between 2022-09-01 and 2022-09-10; 2022-09-11..18 contain only a few hundred
rows total. A split by CALENDAR SPAN (70% of the 18-day width) therefore puts
almost all rows in train and leaves a tiny, unreliable val/test.

Justified alternative (used here): split by TIMESTAMP QUANTILES so that each
split holds a meaningful, chronologically-contiguous share of transactions:
    train  = earliest 70% of transactions (by time)
    val    = next 15%
    test   = latest 15%
This is NOT random: rows are ordered strictly by time and cut at time
quantiles. A fixed time buffer between splits reduces label leakage from
overlapping investigation windows; buffer rows are excluded and counted.

- Transaction-level prediction unit.
- Duplicate rows share a timestamp, so quantile cutoffs keep them together.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TRAIN_FRAC = 0.70
VAL_FRAC = 0.15
BUFFER = pd.Timedelta(hours=1)


def temporal_split(df: pd.DataFrame, ts_col: str = "timestamp",
                   train_frac: float = TRAIN_FRAC,
                   val_frac: float = VAL_FRAC,
                   buffer: pd.Timedelta = BUFFER) -> dict:
    """Return boolean masks for chronological quantile splits + buffer info."""
    ts = pd.to_datetime(df[ts_col])
    train_end = ts.quantile(train_frac)
    val_end = ts.quantile(train_frac + val_frac)

    train_mask = ts <= train_end
    val_mask = (ts > train_end + buffer) & (ts <= val_end)
    test_mask = ts > val_end + buffer
    buffer_mask = ~(train_mask | val_mask | test_mask)

    return {
        "train_mask": train_mask.to_numpy(),
        "val_mask": val_mask.to_numpy(),
        "test_mask": test_mask.to_numpy(),
        "buffer_mask": buffer_mask.to_numpy(),
        "train_end": train_end,
        "val_end": val_end,
        "buffer": buffer,
        "method": "timestamp_quantile",
    }


def summarize(splits: dict, y: np.ndarray) -> dict:
    """Positive/negative counts per split (leakage/quality inspection)."""
    out = {}
    for name in ("train", "val", "test"):
        m = splits[f"{name}_mask"]
        ys = y[m]
        out[name] = {
            "n": int(m.sum()),
            "positives": int((ys == 1).sum()),
            "negatives": int((ys == 0).sum()),
            "pos_rate": float((ys == 1).mean()) if len(ys) else 0.0,
        }
    out["buffer"] = {"n": int(splits["buffer_mask"].sum())}
    return out