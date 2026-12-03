"""Phase 2 feature engineering — single coherent implementation.

Leakage-safety and correctness rules implemented here:

1. Historical features are STRICT: a transaction at timestamp T only sees
   transactions whose timestamp is STRICTLY EARLIER than T. Transactions that
   share a timestamp are collapsed into one batch; no member of a batch ever
   contributes to another member (or to itself). This applies to cumulative
   count/sum/mean AND to the same-day velocity count.
2. Account identity is COMPOSITE:
       sender   key = (from_bank, from_account)
       receiver key = (to_bank,   to_account)
   Grouping keys are used only to compute history; they are never emitted as
   predictive features.
3. amount_ratio is currency-aware: computed only when
   payment_currency == receiving_currency; otherwise NaN (documented; imputed
   at preprocessing time using a train-fitted statistic). A `currency_match`
   flag preserves the signal without comparing unlike currencies.
4. Output is exactly one row per txn_id, in the original transaction order,
   with unique txn_id values. Labels, identifiers and is_duplicate are excluded
   from predictive features.

Raw Phase 1 columns are never modified.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# ---- raw columns consumed from Phase 1 output -----------------------------
BASE_COLS = [
    "txn_id", "timestamp", "from_account", "to_account",
    "from_bank", "to_bank", "amount_received", "amount_paid",
    "receiving_currency", "payment_currency", "payment_format",
]

# low-cardinality categoricals -> one-hot
CAT_COLS = ["payment_format", "payment_currency", "receiving_currency"]

# numeric predictive features (all causal)
NUM_COLS = [
    "amount_received", "amount_paid",
    "log_amount_received", "log_amount_paid",
    "amount_ratio", "currency_match",
    "hour", "day", "dayofweek",
    "sender_prior_count", "sender_prior_sum", "sender_prior_mean",
    "sender_prior_sameday_count",
    "receiver_prior_count", "receiver_prior_sum", "receiver_prior_mean",
    "receiver_prior_sameday_count",
    "from_bank_prior_count", "to_bank_prior_count",
]

FEATURE_COLS = NUM_COLS + CAT_COLS

# must never appear in model input
FORBIDDEN_FEATURES = {
    "is_laundering", "is_duplicate", "txn_id",
    "from_account", "to_account", "from_bank", "to_bank",
}

# composite grouping keys (documented, not emitted)
SENDER_KEY = ["from_bank", "from_account"]
RECEIVER_KEY = ["to_bank", "to_account"]

_PRIOR_COLS = [
    "sender_prior_count", "sender_prior_sum", "sender_prior_mean",
    "sender_prior_sameday_count",
    "receiver_prior_count", "receiver_prior_sum", "receiver_prior_mean",
    "receiver_prior_sameday_count",
    "from_bank_prior_count", "to_bank_prior_count",
]


def _strict_prior(df: pd.DataFrame, group_cols: list[str], value_col: str,
                  prefix: str, date_col: str | None = None) -> None:
    """Assign strict (timestamp < T) prior aggregates to `df` (in place).

    Method: collapse rows into one batch per (group_cols, timestamp), compute
    the cumulative count/sum across batches ordered by timestamp, subtract the
    current batch to obtain the strictly-earlier total, then map back to rows.
    Because batches are unique per (group_cols, timestamp), the left merge is
    1:1 and preserves row order.
    """
    work = df[group_cols + ["timestamp", value_col]].reset_index(drop=True)
    if date_col is not None:
        work[date_col] = df[date_col].to_numpy()

    keys = group_cols + ["timestamp"]
    batch = (work.groupby(keys, as_index=False)
             .agg(_cnt=(value_col, "size"), _sum=(value_col, "sum")))
    batch = batch.sort_values(keys)
    batch["_pc"] = batch.groupby(group_cols)["_cnt"].cumsum() - batch["_cnt"]
    batch["_ps"] = batch.groupby(group_cols)["_sum"].cumsum() - batch["_sum"]

    m = work.merge(batch[keys + ["_pc", "_ps"]], on=keys, how="left")
    df[prefix + "_prior_count"] = m["_pc"].to_numpy()
    df[prefix + "_prior_sum"] = m["_ps"].to_numpy()
    df[prefix + "_prior_mean"] = (
        df[prefix + "_prior_sum"] /
        df[prefix + "_prior_count"].replace(0, np.nan)
    ).fillna(0.0)

    if date_col is not None:
        keys2 = group_cols + [date_col, "timestamp"]
        b2 = (work.groupby(keys2, as_index=False)
              .agg(_c=(value_col, "size")))
        b2 = b2.sort_values(keys2)
        b2["_pc"] = (b2.groupby(group_cols + [date_col])["_c"].cumsum()
                     - b2["_c"])
        m2 = work.merge(b2[keys2 + ["_pc"]], on=keys2, how="left")
        df[prefix + "_prior_sameday_count"] = m2["_pc"].to_numpy()


def build_features(base: pd.DataFrame) -> pd.DataFrame:
    """Return exactly one row per txn_id (original order) + FEATURE_COLS.

    `base` must contain BASE_COLS. The label/ids/duplicate flag are not inputs.
    """
    if not set(BASE_COLS).issubset(base.columns):
        missing = [c for c in BASE_COLS if c not in base.columns]
        raise ValueError(f"missing base columns: {missing}")

    df = base.loc[:, BASE_COLS].reset_index(drop=True).copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["_date"] = df["timestamp"].dt.normalize()

    # simple transaction-level numeric features
    df["log_amount_received"] = np.log1p(df["amount_received"].clip(lower=0))
    df["log_amount_paid"] = np.log1p(df["amount_paid"].clip(lower=0))
    same_cur = df["payment_currency"] == df["receiving_currency"]
    df["currency_match"] = same_cur.astype("float32")
    df["amount_ratio"] = np.where(
        same_cur,
        df["amount_received"] / df["amount_paid"].replace(0, np.nan),
        np.nan,
    )
    df["hour"] = df["timestamp"].dt.hour
    df["day"] = df["timestamp"].dt.day
    df["dayofweek"] = df["timestamp"].dt.day_of_week

    for c in _PRIOR_COLS:
        df[c] = 0.0

    # strict historical aggregates (composite account identity)
    _strict_prior(df, SENDER_KEY, "amount_paid", "sender", date_col="_date")
    _strict_prior(df, RECEIVER_KEY, "amount_received", "receiver", date_col="_date")

    # strict bank-level prior activity (grouping only, never emitted)
    _strict_prior(df, ["from_bank"], "amount_paid", "from_bank")
    _strict_prior(df, ["to_bank"], "amount_received", "to_bank")

    out = df[["txn_id", "timestamp"] + FEATURE_COLS].copy()
    for c in NUM_COLS:
        out[c] = out[c].astype("float32")

    # ---- output guarantees ----
    if out["txn_id"].duplicated().any():
        raise ValueError("duplicate txn_id in feature output")
    if not out["txn_id"].equals(base["txn_id"].reset_index(drop=True)):
        raise ValueError("feature output does not preserve original order")
    return out


def assert_no_leakage(feature_cols) -> None:
    bad = set(feature_cols) & FORBIDDEN_FEATURES
    if bad:
        raise ValueError(f"forbidden columns in features: {bad}")
    if "is_laundering" in feature_cols:
        raise ValueError("label leaked into features")