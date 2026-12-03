"""Unit tests for the Phase 1 AML pipeline (schema, timestamps, duplicates, ids).

These use small in-memory fixtures so they run fast and stay memory-light.
Run inside the verified Docker python:3.11 environment:
    python -m pytest -q tests
"""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import aml_pipeline as P  # noqa: E402


def _txn_row(ts="2022/09/01 10:00", frm=1, acct="A1", to=2, toacct="B1",
             amt_rec=100.0, rec_cur="US Dollar", amt_paid=100.0,
             pay_cur="US Dollar", fmt="Cheque", label=0):
    return {
        "Timestamp": ts, "From Bank": frm, "Account": acct, "To Bank": to,
        "Account.1": toacct, "Amount Received": amt_rec,
        "Receiving Currency": rec_cur, "Amount Paid": amt_paid,
        "Payment Currency": pay_cur, "Payment Format": fmt, "Is Laundering": label,
    }


# ---- schema validation ----
def test_validate_schema_ok():
    df = pd.DataFrame([_txn_row()])
    P.validate_raw_columns(df, P.TRANS_COLUMNS, "test")  # must not raise


def test_validate_schema_missing_column_raises():
    df = pd.DataFrame([_txn_row()]).drop(columns=["Payment Format"])
    with pytest.raises(P.SchemaError):
        P.validate_raw_columns(df, P.TRANS_COLUMNS, "test")


# ---- timestamp parsing ----
def test_parse_timestamp_valid():
    s = pd.Series(["2022/09/01 10:00", "2022/09/18 16:18"])
    out = P.parse_timestamp_series(s)
    assert out.notna().all()
    assert out.iloc[0] == pd.Timestamp("2022-09-01 10:00:00")


def test_parse_timestamp_invalid_becomes_nat():
    s = pd.Series(["2022/09/01 10:00", "not-a-date"])
    out = P.parse_timestamp_series(s)
    assert out.iloc[0] == pd.Timestamp("2022-09-01 10:00:00")
    assert pd.isna(out.iloc[1])


# ---- duplicate handling ----
def test_duplicate_flag_marks_second_occurrence():
    df = pd.DataFrame([_txn_row(), _txn_row(), _txn_row(amt_paid=200.0)])
    mask = P.flag_duplicates(df, P.TRANS_COLUMNS)
    assert mask.tolist() == [False, True, False]


# ---- transaction id stability & uniqueness ----
def test_txn_id_stable_and_unique():
    v1 = _txn_row().values()
    v2 = _txn_row().values()
    # same row index + same content -> identical id (stable)
    assert P.make_txn_id(0, v1) == P.make_txn_id(0, v2)
    # duplicate content at a different row index -> different id (unique key)
    assert P.make_txn_id(0, v1) != P.make_txn_id(1, v1)
    # deterministic across calls
    assert P.make_txn_id(7, v1) == P.make_txn_id(7, v1)
    # id format
    assert P.make_txn_id(0, v1).startswith("txn_")


def test_account_id_stable():
    assert P.make_account_id(1, "A1") == P.make_account_id(1, "A1")
    assert P.make_account_id(1, "A1") != P.make_account_id(2, "A1")
    assert P.make_account_id(1, "A1").startswith("acct_")


# ---- label isolation ----
def test_split_label_isolates_label():
    df = pd.DataFrame([_txn_row(label=1)]).rename(columns=P.TXN_RENAME)
    df["txn_id"] = [P.make_txn_id(0, _txn_row(label=1).values())]
    features, labels = P.split_label(df)
    assert "is_laundering" not in features.columns
    assert "is_laundering" in labels.columns
    assert list(labels.columns) == ["txn_id", "is_laundering"]


def test_split_label_missing_raises():
    df = pd.DataFrame([_txn_row()]).drop(columns=["Is Laundering"])
    df["txn_id"] = ["txn_x"]
    with pytest.raises(P.ValidationError):
        P.split_label(df)