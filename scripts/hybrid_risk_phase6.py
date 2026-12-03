"""Phase 6 — Hybrid risk scoring helpers (pure, deterministic).

Score conventions:
- xgb_prob  : supervised probability in [0,1], higher = more suspicious.
- graph_prob: GraphSAGE sigmoid in [0,1], higher = more suspicious (verified).
- anom_raw  : anomaly score, oriented higher = more anomalous; normalized to
              [0,1] via TRAIN-based percentile (no test labels).

Risk score = 100 * weighted combination of normalized components in [0,1].
Contributions are model contributions, NOT causal explanations.
"""
from __future__ import annotations

from typing import Iterable

import numpy as np

CATEGORIES = ["Low", "Medium", "High", "Critical"]
CATEGORY_CUTS = (50.0, 75.0, 90.0)  # on 0..100 scale (policy choice, not test-tuned)


def percentile_norm(ref: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Map x to [0,1] by rank relative to reference (train) distribution."""
    s = np.sort(np.asarray(ref))
    return (np.searchsorted(s, x, side="right") / len(s)).astype(np.float32)


def weighted_combine(components: dict, weights: dict) -> np.ndarray:
    """Weighted sum of [0,1] components -> [0,1] score."""
    out = np.zeros(len(next(iter(components.values()))), dtype=np.float32)
    for name, w in weights.items():
        out += w * components[name]
    return out


def risk_category(score100):
    s = float(score100)
    if s < CATEGORY_CUTS[0]:
        return "Low"
    if s < CATEGORY_CUTS[1]:
        return "Medium"
    if s < CATEGORY_CUTS[2]:
        return "High"
    return "Critical"


def assign_categories(scores100: Iterable[float]) -> list:
    return [risk_category(s) for s in scores100]


def explain(components: dict, weights: dict, score100: float) -> dict:
    """Deterministic per-transaction explanation (no LLM)."""
    contrib = {n: float(weights[n] * components[n][0]) for n in weights}
    main = max(contrib, key=contrib.get)
    parts = "; ".join(f"{n}={components[n][0]:.3f}*{weights[n]:.2f}={contrib[n]:.3f}"
                      for n in weights)
    return {"score": round(float(score100), 4),
            "category": risk_category(score100),
            "contributions": contrib,
            "main_signal": main,
            "explanation": f"{parts} -> score {score100:.1f} ({risk_category(score100)}); main={main}"}


def confusion_counts(y, pred):
    y = np.asarray(y); pred = np.asarray(pred)
    tp = int(((y == 1) & (pred == 1)).sum()); tn = int(((y == 0) & (pred == 0)).sum())
    fp = int(((y == 0) & (pred == 1)).sum()); fn = int(((y == 1) & (pred == 0)).sum())
    return tn, fp, fn, tp


def prf(y, pred):
    tn, fp, fn, tp = confusion_counts(y, pred)
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return p, r, f


def precision_at_k(y, scores, k):
    y = np.asarray(y); scores = np.asarray(scores); k = min(k, len(y))
    order = np.argsort(-scores, kind="stable")[:k]
    tp = int((y[order] == 1).sum())
    return {"k": int(k), "tp": tp, "precision": tp / k if k else 0.0,
            "recall": tp / int((y == 1).sum()) if (y == 1).any() else 0.0}


def best_threshold(y, score):
    from sklearn.metrics import precision_recall_curve
    prec, rec, thr = precision_recall_curve(y, score)
    f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = int(np.argmax(f1))
    return float(thr[i]) if i < len(thr) else 0.5