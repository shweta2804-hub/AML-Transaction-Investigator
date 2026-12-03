"""Phase 3 tests: evaluation calculations (pure functions, no models).

Run in Docker:
    python -m pytest -q tests/test_phase3.py
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import evaluate_phase3 as E  # noqa: E402


def test_confusion_counts():
    y = [1, 1, 0, 0, 1, 0]
    pred = [1, 0, 1, 0, 1, 1]
    tn, fp, fn, tp = E.confusion_counts(y, pred)
    assert (tn, fp, fn, tp) == (1, 2, 1, 2)


def test_prf():
    y = [1, 1, 0, 0]
    pred = [1, 0, 1, 0]
    p, r, f = E.prf(y, pred)
    assert p == pytest.approx(0.5)
    assert r == pytest.approx(0.5)
    assert f == pytest.approx(0.5)


def test_precision_at_k():
    y = np.array([0, 1, 1, 0, 1])
    scores = np.array([0.9, 0.8, 0.7, 0.6, 0.5])
    res = E.precision_at_k(y, scores, 3)
    assert res["k"] == 3
    assert res["tp"] == 2          # top-3 are indices 0,1,2 -> labels 0,1,1
    assert res["precision"] == pytest.approx(2 / 3)
    assert res["total_alerts"] == 3


def test_threshold_sensitivity_monotonic_alerts():
    y = np.array([0, 0, 0, 1, 1])
    scores = np.array([0.1, 0.4, 0.5, 0.6, 0.9])
    rows = E.threshold_sensitivity(y, scores, [0.2, 0.5, 0.8])
    alerts = [r["total_alerts"] for r in rows]
    # higher threshold -> fewer or equal alerts
    assert alerts[0] >= alerts[1] >= alerts[2]


def test_pr_curve_data_shapes():
    y = np.array([0, 1, 0, 1, 1])
    scores = np.array([0.1, 0.9, 0.2, 0.8, 0.7])
    prec, rec, thr = E.pr_curve_data(y, scores)
    assert len(prec) == len(rec)
    assert len(thr) == len(prec) - 1


def test_best_val_threshold_returns_float():
    y = np.array([0, 1, 0, 1])
    p = np.array([0.1, 0.9, 0.2, 0.8])
    t = E.best_val_threshold(y, p)
    assert isinstance(t, float)
    assert 0.0 <= t <= 1.0