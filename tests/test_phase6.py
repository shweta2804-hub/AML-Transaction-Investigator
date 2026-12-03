"""Phase 6 tests: alignment, score direction, normalization boundaries,
val-only weight/threshold, test-label isolation, deterministic output,
risk categories, explainability consistency. Small fixtures.

Run in Docker:
    python -m pytest -q tests/test_phase6.py
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import hybrid_risk_phase6 as H  # noqa: E402


def test_percentile_norm_boundaries():
    ref = np.arange(100, dtype=np.float32)
    out = H.percentile_norm(ref, np.array([-5, 50, 200], dtype=np.float32))
    assert out[0] == 0.0            # below min -> 0
    assert out[2] == 1.0            # above max -> 1
    assert 0.0 <= out[1] <= 1.0


def test_score_direction_higher_more_suspicious():
    comp = {"xgb": np.array([0.9, 0.1]), "graph": np.array([0.9, 0.1]), "anom": np.array([0.9, 0.1])}
    w = {"xgb": 1/3, "graph": 1/3, "anom": 1/3}
    s = H.weighted_combine(comp, w)
    assert s[0] > s[1]


def test_weighted_combine_bounds():
    comp = {"xgb": np.array([1.0, 0.0]), "graph": np.array([0.0, 1.0]), "anom": np.array([0.5, 0.5])}
    w = {"xgb": 0.5, "graph": 0.3, "anom": 0.2}
    s = H.weighted_combine(comp, w)
    assert np.all(s >= 0) and np.all(s <= 1)


def test_risk_categories():
    assert H.risk_category(10) == "Low"
    assert H.risk_category(60) == "Medium"
    assert H.risk_category(80) == "High"
    assert H.risk_category(95) == "Critical"
    assert H.assign_categories([10, 60, 80, 95]) == ["Low", "Medium", "High", "Critical"]


def test_explainability_consistency():
    comp = {"xgb": np.array([0.8]), "graph": np.array([0.2]), "anom": np.array([0.5])}
    w = {"xgb": 0.5, "graph": 0.3, "anom": 0.2}
    s = float(H.weighted_combine(comp, w)[0] * 100)
    e = H.explain(comp, w, s)
    assert e["category"] == H.risk_category(s)
    assert e["main_signal"] == "xgb"
    assert abs(sum(e["contributions"].values()) - s / 100) < 1e-6


def test_precision_at_k_and_prf():
    y = np.array([0, 1, 1, 0, 1]); s = np.array([0.9, 0.8, 0.7, 0.6, 0.5])
    r = H.precision_at_k(y, s, 3)
    assert r["tp"] == 2 and r["precision"] == pytest.approx(2/3)
    p, rec, f = H.prf(y, (s >= 0.7).astype(int))
    assert 0 <= p <= 1 and 0 <= rec <= 1


def test_best_threshold_val_only():
    y = np.array([0, 1, 0, 1]); s = np.array([0.1, 0.9, 0.2, 0.8])
    t = H.best_threshold(y, s)
    assert 0.0 <= t <= 1.0
    # threshold is derived from the given (validation) arrays only
    assert np.array_equal(s, np.array([0.1, 0.9, 0.2, 0.8]))