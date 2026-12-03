# Phase 6 — Hybrid Risk Scoring

> Synthetic data (IBM AML-Data HI-Small). Metrics do NOT represent real-world AML performance.

## Goal
Fuse the three transaction-level signals into one explainable 0–100 risk score and
test — honestly — whether fusion beats the best single model.

## Signals (regenerated from SAVED models; no retrain)
| Signal | Source | Direction |
|---|---|---|
| `xgb` | Phase 2 XGBoost (`models/phase2_v1`) | higher = more suspicious |
| `graph` | Phase 4 GraphSAGE (`models/phase4_v1`), neighbors recomputed strictly-historically | higher = more suspicious |
| `anom` | Phase 5 IsolationForest (`models/phase5_v1`) | oriented higher = more anomalous |

All signals aligned by `txn_id` (graph by id, not row position, to avoid ordering mismatch).

## Method
- **Normalization:** percentile/rank vs the TRAIN distribution (no test leakage) → [0,1].
- **Fusion:** `score = 100 * Σ wᵢ·componentᵢ`.
- **Categories:** Low <50 ≤ Medium <75 ≤ High <90 ≤ Critical (policy cuts, not test-tuned).
- **Selection:** strategy weights + threshold chosen on VALIDATION only; TEST evaluated once.
- **Explainability:** deterministic per-transaction contributions `wᵢ·componentᵢ` (model
  contributions, NOT causal explanations).

## Strategies (test)
| Strategy | Weights | F1 | PR-AUC | ROC-AUC | Prec | Recall | Alerts |
|---|---|---|---|---|---|---|---|
| **A_xgb (champion)** | xgb 1.0 | **0.2651** | 0.1769 | 0.9824 | 0.210 | 0.360 | 2,656 |
| B_xgb_graph | xgb 1.0, graph 0.0 | 0.2651 | 0.1769 | 0.9824 | 0.210 | 0.360 | 2,656 |
| C_xgb_anom | xgb 1.0, anom 0.0 | 0.2651 | 0.1769 | 0.9824 | 0.210 | 0.360 | 2,656 |
| D_three_equal | 1/3 each | 0.1452 | 0.0743 | 0.9489 | 0.099 | 0.272 | 4,251 |
| E_weighted3 | xgb 1.0, graph 0, anom 0 | 0.2651 | 0.1769 | 0.9824 | 0.210 | 0.360 | 2,656 |

Validation-driven selection collapsed B/C/E to XGBoost-only; the equal-weight fusion (D) was worse.

## Risk distribution (test, champion)
| Category | Count |
|---|---|
| Low | 674,018 |
| Medium | 35,347 |
| High | 11,204 |
| Critical | 14,642 |

## Result (honest negative)
**The hybrid did NOT beat XGBoost alone.** GraphSAGE and the anomaly score added no
validation F1, so the fusion weight on them went to zero. Added complexity is not
justified on this dataset. XGBoost (Phase 2) remains the recommended detector.

## Reproduce
```
docker build -f scripts/Dockerfile.phase6 -t aml-py5 .
docker run --rm -v "$PWD:/app" -w /app aml-py5 python -m pytest -q tests/test_phase6.py
docker run --rm -v "$PWD:/app" -w /app aml-py5 python scripts/evaluate_hybrid_phase6.py
```

## Artifacts
- `reports/phase6/`: `ablation.csv`, `precision_at_k.csv`, `pr_curves.csv`,
  `risk_distribution.csv`, `confusion_matrices.json`, `run_metadata.json`, PR/confusion PNGs.
- `models/phase6_v1/transaction_scores.parquet`: per-txn scores, category, main signal, explanation.
- Tests: **7 passed** (`tests/test_phase6.py`).