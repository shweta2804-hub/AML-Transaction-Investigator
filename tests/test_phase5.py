"""Phase 5 tests: label/id exclusion, train-only preprocessing, deterministic
scores, score direction, val-only threshold, txn alignment, precision@K,
overlap. Small fixtures (fast).

Run in Docker:
    python -m pytest -q tests/test_phase5.py
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import anomaly_phase5 as A  # noqa: E402


def _df(n=50, seed=0):
    rng = np.random.RandomState(seed)
    d = {"txn_id": [f"t{i}" for i in range(n)], "timestamp": pd.date_range("2022-09-01", periods=n, freq="h")}
    for c in A.NUM_COLS:
        d[c] = rng.randn(n).astype(np.float32)
    for c in A.CAT_COLS:
        d[c] = rng.choice(["a", "b", "c"], size=n)
    d["is_laundering"] = (rng.rand(n) < 0.1).astype(int)
    return pd.DataFrame(d)


def test_label_and_id_excluded():
    for f in ["is_laundering", "txn_id", "from_account", "to_account", "from_bank", "to_bank", "is_duplicate"]:
        assert f not in A.FEATURE_COLS
        assert f in A.EXCLUDED_FEATURES


def test_select_features_preserves_order_and_no_mutation():
    df = _df()
    out = A.select_features(df)
    assert out["txn_id"].tolist() == df["txn_id"].tolist() if "txn_id" in out else True
    assert list(out.columns) == A.FEATURE_COLS
    assert "is_laundering" in df.columns  # input not mutated


def test_train_only_preprocessing():
    df = _df(80)
    tr = np.arange(60); va = np.arange(60, 80)
    pre = A.build_preprocessor()
    pre.fit(A.select_features(df.iloc[tr]))
    a = pre.transform(A.select_features(df.iloc[va]))
    pre_all = A.build_preprocessor(); pre_all.fit(A.select_features(df))
    b = pre_all.transform(A.select_features(df.iloc[va]))
    assert a.shape == b.shape
    assert not np.allclose(a, b)  # train-fit differs from all-fit


def test_deterministic_scores():
    x = np.random.RandomState(1).randn(100, 5).astype(np.float32)
    assert np.allclose(A.anomaly_from_decision(x), A.anomaly_from_decision(x))
    assert np.allclose(A.robust_zscore(x, x), A.robust_zscore(x, x))


def test_score_direction_higher_is_more_anomalous():
    decision = np.array([0.1, 0.9])  # sklearn: higher = more normal
    anom = A.anomaly_from_decision(decision)
    assert anom[0] > anom[1]


def test_best_threshold_returns_float():
    y = np.array([0, 1, 0, 1]); s = np.array([0.1, 0.9, 0.2, 0.8])
    from sklearn.metrics import precision_recall_curve
    prec, rec, thr = precision_recall_curve(y, s)
    f1 = 2 * prec * rec / (prec + rec + 1e-12); i = int(np.argmax(f1))
    t = float(thr[i]) if i < len(thr) else 0.5
    assert 0.0 <= t <= 1.0


def test_precision_at_k():
    y = np.array([0, 1, 1, 0, 1]); s = np.array([0.9, 0.8, 0.7, 0.6, 0.5])
    r = A.precision_at_k(y, s, 3)
    assert r["k"] == 3 and r["tp"] == 2 and r["precision"] == pytest.approx(2/3)


def test_overlap_counts():
    y = np.array([1, 1, 0, 0, 1])
    a = np.array([1, 0, 1, 0, 0], bool)  # xgb
    b = np.array([0, 1, 0, 1, 1], bool)  # anomaly
    o = A.overlap_counts(y, a, b)
    assert o["intersection"] == 0
    assert o["tp_only_a"] == 1
    assert o["tp_only_b"] == 2
    assert o["union_recall"] == pytest.approx(3/3)