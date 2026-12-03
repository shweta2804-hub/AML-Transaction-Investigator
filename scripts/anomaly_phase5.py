"""Phase 5 — Anomaly detection helpers (unsupervised; no labels in training).

Feature selection, train-only preprocessing, score-direction normalization,
threshold-independent metrics, and alert-overlap analysis.

Score direction convention: ALL anomaly scores are oriented so that
HIGHER = MORE SUSPICIOUS. sklearn's decision_function/score_samples are
"higher = more normal", so we negate them.
"""
from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

import features as F

# reuse the exact Phase 2 feature schema (numeric + one-hot categoricals)
FEATURE_COLS = list(F.FEATURE_COLS)
CAT_COLS = list(F.CAT_COLS)
NUM_COLS = list(F.NUM_COLS)

# never allowed as model input
EXCLUDED_FEATURES = set(F.FORBIDDEN_FEATURES) | {"timestamp"}


def select_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return only model features; fail if any forbidden column sneaks in."""
    bad = set(FEATURE_COLS) & EXCLUDED_FEATURES
    if bad:
        raise ValueError(f"forbidden features present: {bad}")
    missing = [c for c in FEATURE_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"missing feature columns: {missing}")
    return df.loc[:, FEATURE_COLS].copy()


def build_preprocessor():
    """Train-fitted preprocessing: median impute + scale numeric, one-hot cats."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    return ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")),
                          ("scale", StandardScaler())]), NUM_COLS),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT_COLS),
    ])


def anomaly_from_decision(decision: np.ndarray) -> np.ndarray:
    """Orient sklearn decision scores so higher = more anomalous."""
    return -np.asarray(decision, dtype=np.float32)


def precision_at_k(y, scores, k):
    y = np.asarray(y); scores = np.asarray(scores)
    k = min(k, len(y))
    order = np.argsort(-scores, kind="stable")[:k]
    tp = int((y[order] == 1).sum())
    return {"k": int(k), "tp": tp, "precision": tp / k if k else 0.0,
            "recall": tp / int((y == 1).sum()) if (y == 1).any() else 0.0,
            "total_alerts": int(k)}


def overlap_counts(y, alert_a, alert_b):
    """Alert-set overlap + true-positive breakdown (statistical, not causal)."""
    y = np.asarray(y); a = np.asarray(alert_a, bool); b = np.asarray(alert_b, bool)
    pos = y == 1
    inter = a & b
    union = a | b
    only_a = a & ~b
    only_b = b & ~a
    return {
        "alerts_a": int(a.sum()), "alerts_b": int(b.sum()),
        "intersection": int(inter.sum()),
        "only_a": int(only_a.sum()), "only_b": int(only_b.sum()),
        "union_alerts": int(union.sum()),
        "tp_a": int((a & pos).sum()), "tp_b": int((b & pos).sum()),
        "tp_intersection": int((inter & pos).sum()),
        "tp_only_a": int((only_a & pos).sum()),
        "tp_only_b": int((only_b & pos).sum()),
        "tp_union": int((union & pos).sum()),
        "total_positives": int(pos.sum()),
        "union_recall": float((union & pos).sum() / pos.sum()) if pos.any() else 0.0,
        "note": "Statistical overlap only; genuine complementarity requires "
                "tp_only_a > 0 (anomaly catches positives XGBoost misses).",
    }


def robust_zscore(train: np.ndarray, other: np.ndarray) -> np.ndarray:
    """Higher = more anomalous robust z (median/IQR) per row (max over feats)."""
    med = np.median(train, axis=0)
    q25, q75 = np.percentile(train, [25, 75], axis=0)
    iqr = (q75 - q25) + 1e-9
    z = np.abs((other - med) / iqr)
    return z.max(axis=1).astype(np.float32)