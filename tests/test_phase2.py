"""Phase 2 tests: composite identity, strict same-timestamp exclusion, strictly
earlier aggregates, same-day history, currency-aware ratio, unique/stable ids,
leakage, temporal split, reproducibility. Small fixtures (fast, low memory).

Run in Docker:
    python -m pytest -q tests/test_phase2.py
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import features as F  # noqa: E402
import split as S  # noqa: E402


def _row(txn_id, ts, from_account, to_account, amt_paid,
         amt_received=None, from_bank=1, to_bank=2,
         fmt="Cheque", pay_cur="US Dollar", rec_cur="US Dollar"):
    return {
        "txn_id": txn_id, "timestamp": ts, "from_account": from_account,
        "to_account": to_account, "from_bank": from_bank, "to_bank": to_bank,
        "amount_received": amt_paid if amt_received is None else amt_received,
        "amount_paid": amt_paid, "receiving_currency": rec_cur,
        "payment_currency": pay_cur, "payment_format": fmt,
    }


# ---- leakage ----
def test_forbidden_not_in_features():
    assert "is_laundering" not in F.FEATURE_COLS
    assert "is_duplicate" not in F.FEATURE_COLS
    for k in F.SENDER_KEY + F.RECEIVER_KEY:
        assert k not in F.FEATURE_COLS
    F.assert_no_leakage(F.FEATURE_COLS)


def test_assert_no_leakage_raises_on_label():
    with pytest.raises(ValueError):
        F.assert_no_leakage(F.FEATURE_COLS + ["is_laundering"])


# ---- composite account identity ----
def test_composite_account_identity():
    rows = [
        _row("t1", "2022/09/01 00:00", "A", "B", 100.0, from_bank=1),
        _row("t2", "2022/09/01 01:00", "A", "B", 200.0, from_bank=2),  # same acct, diff bank
        _row("t3", "2022/09/01 02:00", "A", "B", 300.0, from_bank=1),
    ]
    out = F.build_features(pd.DataFrame(rows)).set_index("txn_id")
    assert out.loc["t1", "sender_prior_count"] == 0
    assert out.loc["t2", "sender_prior_count"] == 0   # (2,A) is a distinct identity
    assert out.loc["t3", "sender_prior_count"] == 1   # only t1 precedes in (1,A)
    assert out.loc["t3", "sender_prior_sum"] == 100.0


# ---- same-timestamp batch exclusion ----
def test_same_timestamp_batch_exclusion():
    rows = [
        _row("t1", "2022/09/01 00:00", "A", "B", 100.0),
        _row("t2", "2022/09/01 00:00", "A", "B", 200.0),  # identical timestamp
        _row("t3", "2022/09/01 01:00", "A", "B", 300.0),
    ]
    out = F.build_features(pd.DataFrame(rows)).set_index("txn_id")
    # t1 and t2 share a timestamp: neither sees the other
    assert out.loc["t1", "sender_prior_count"] == 0
    assert out.loc["t2", "sender_prior_count"] == 0
    assert out.loc["t1", "sender_prior_sum"] == 0.0
    assert out.loc["t2", "sender_prior_sum"] == 0.0
    # t3 sees BOTH earlier rows
    assert out.loc["t3", "sender_prior_count"] == 2
    assert out.loc["t3", "sender_prior_sum"] == 300.0


# ---- strictly earlier cumulative ----
def test_strictly_earlier_cumulative():
    rows = [
        _row("t1", "2022/09/01 00:00", "A", "B", 100.0),
        _row("t2", "2022/09/01 01:00", "A", "B", 200.0),
        _row("t3", "2022/09/01 02:00", "A", "B", 300.0),
    ]
    out = F.build_features(pd.DataFrame(rows)).set_index("txn_id")
    assert out.loc["t1", "sender_prior_count"] == 0
    assert out.loc["t2", "sender_prior_count"] == 1
    assert out.loc["t2", "sender_prior_sum"] == 100.0
    assert out.loc["t3", "sender_prior_count"] == 2
    assert out.loc["t3", "sender_prior_sum"] == 300.0      # 100+200, excludes current
    assert out.loc["t3", "sender_prior_mean"] == 150.0


# ---- same-day history ----
def test_sameday_history():
    rows = [
        _row("t1", "2022/09/01 00:00", "A", "B", 10.0),
        _row("t2", "2022/09/01 05:00", "A", "B", 20.0),
        _row("t3", "2022/09/02 00:00", "A", "B", 40.0),  # next day
    ]
    out = F.build_features(pd.DataFrame(rows)).set_index("txn_id")
    assert out.loc["t1", "sender_prior_sameday_count"] == 0
    assert out.loc["t2", "sender_prior_sameday_count"] == 1
    assert out.loc["t3", "sender_prior_sameday_count"] == 0
    assert out.loc["t3", "sender_prior_count"] == 2   # cumulative still counts prior day


# ---- currency-aware ratio ----
def test_currency_mismatch_ratio_nan():
    rows = [
        _row("t1", "2022/09/01 00:00", "A", "B", 100.0,
             amt_received=100.0, pay_cur="US Dollar", rec_cur="US Dollar"),
        _row("t2", "2022/09/01 01:00", "A", "B", 200.0,
             amt_received=200.0, pay_cur="US Dollar", rec_cur="Euro"),
    ]
    out = F.build_features(pd.DataFrame(rows)).set_index("txn_id")
    assert out.loc["t1", "amount_ratio"] == 1.0
    assert out.loc["t1", "currency_match"] == 1.0
    assert pd.isna(out.loc["t2", "amount_ratio"])
    assert out.loc["t2", "currency_match"] == 0.0


# ---- unique ids, order, determinism ----
def test_unique_ids_order_and_deterministic():
    rows = [_row(f"t{i}", f"2022/09/01 0{i}:00", "A", "B", float(i))
            for i in range(1, 5)]
    base = pd.DataFrame(rows)
    a = F.build_features(base)
    b = F.build_features(base)
    assert a["txn_id"].is_unique
    assert a["txn_id"].tolist() == base["txn_id"].tolist()   # order preserved
    pd.testing.assert_frame_equal(a, b)                     # deterministic


# ---- temporal split ----
def test_temporal_split_ordered_and_disjoint():
    ts = pd.date_range("2022-09-01", periods=100, freq="h")
    sp = S.temporal_split(pd.DataFrame({"timestamp": ts}))
    assert sp["train_end"] < sp["val_end"]
    both = (sp["train_mask"].astype(int) + sp["val_mask"].astype(int)
            + sp["test_mask"].astype(int))
    assert both.max() <= 1
    assert ts[sp["train_mask"]].max() <= ts[sp["val_mask"]].min()
    assert ts[sp["val_mask"]].max() <= ts[sp["test_mask"]].min()


def test_split_summary_counts():
    ts = pd.date_range("2022-09-01", periods=100, freq="h")
    y = np.zeros(100, dtype=int)
    y[:5] = 1
    sp = S.temporal_split(pd.DataFrame({"timestamp": ts}))
    summ = S.summarize(sp, y)
    assert summ["train"]["n"] + summ["val"]["n"] + summ["test"]["n"] <= 100
    assert summ["train"]["positives"] >= 1


# ---- reproducibility ----
def test_model_deterministic_with_seed():
    from sklearn.linear_model import LogisticRegression
    rng = np.random.RandomState(0)
    X = rng.randn(200, 5)
    y = (X[:, 0] + rng.randn(200) > 0).astype(int)
    p1 = LogisticRegression(random_state=42).fit(X, y).predict(X)
    p2 = LogisticRegression(random_state=42).fit(X, y).predict(X)
    assert (p1 == p2).all()