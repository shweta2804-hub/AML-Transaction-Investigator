# Phase 3 — Model Evaluation (Implementation & Results)

**Status:** DONE — evaluated saved Phase 2 models (no retraining) in Docker image `aml-py3`.
**Inputs:** `models/phase2_v1/{models.pkl, features.parquet}`, `data/processed/hi_small_v1/labels.parquet`.
**Outputs:** `reports/phase3/` (see below). **Tests:** `tests/test_phase3.py` (6 passed).

> Dataset is **synthetic**; metrics describe simulated typologies only.

## 1. What was produced

| File | Content |
|---|---|
| `model_comparison.csv` / `phase3_report.md` | Per-model test metrics at validation-selected thresholds. |
| `pr_curve_<model>.png`, `pr_curves.csv` | Precision-recall curves (test). |
| `confusion_<model>.png`, `confusion_matrices.json` | Confusion matrices (test). |
| `threshold_sensitivity.csv` | Precision/recall/F1/TP/FP/alerts across thresholds (test). |
| `analyst_capacity.csv` | Precision@K / recall@K for K in {100,500,1k,5k,10k}. |
| `feature_importance.csv` | XGBoost impurity importances (importance ≠ causal). |
| `class_distribution.json` | Split counts, boundaries, daily positive rates (temporal shift). |

## 2. Model comparison (test, validation thresholds)

| model | thr | prec | rec | F1 | alerts | TP | FP |
|---|---|---|---|---|---|---|---|
| logreg | 0.955 | 0.0126 | 0.5918 | 0.0248 | 72,382 | 915 | 71,467 |
| random_forest | 0.951 | 0.1719 | 0.2122 | 0.1899 | 1,908 | 328 | 1,580 |
| xgboost | 0.981 | 0.2097 | 0.3603 | 0.2651 | 2,656 | 557 | 2,099 |

## 3. Analyst capacity (precision@K, test)

| K | logreg | random_forest | xgboost |
|---|---|---|---|
| 100 | 0.000 | 0.340 | 0.380 |
| 1000 | 0.004 | 0.221 | 0.275 |
| 5000 | 0.0032 | 0.108 | 0.156 |

XGBoost gives the best precision at every capacity → recommended for an analyst workflow (top-K triage).

## 4. Temporal / class shift

- Boundaries: train_end=2022-09-07 14:55, val_end=2022-09-09 03:16, 1h buffer.
- Positive rate rises across splits: train 0.0008 → val 0.0010 → test 0.0021. The later window is denser in positives (possible temporal distribution shift); reported, not corrected.

## 5. Feature importance (XGBoost, impurity-based)

Top: `payment_format_ACH` (0.32), `payment_format_Credit Card` (0.07), `sender_prior_count` (0.052), `currency_match` (0.038). **Importance is a model-internal gain ranking, not a causal effect.**

## 6. Recommendation

**XGBoost** — highest test F1 (0.265) and PR-AUC, and best precision@K. Logistic Regression is the interpretable baseline but floods analysts (72k alerts). Random Forest is a middle ground. All conclusions are on synthetic data.

## 7. Limitations

- Synthetic data; not real-world banking performance.
- Short, front-loaded 18-day window; quantile split used; test has higher positive rate (shift).
- Heavy class imbalance (0.1–0.2% positives) makes precision the binding constraint.
- Impurity feature importance is not causal.

## 8. Commands

```
docker build -f scripts/Dockerfile.phase3 -t aml-py3 .
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/tests:/app/tests" -w /app aml-py3 \
  sh -c "python -m pytest -q tests/test_phase3.py"
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/data:/app/data" \
  -v "<proj>/models:/app/models" -v "<proj>/reports:/app/reports" -w /app aml-py3 \
  sh -c "python scripts/evaluate_phase3.py"
```

## 9. Tests (6 passed)

Confusion counts, PRF, precision@K, threshold monotonicity, PR-curve shapes, best-val threshold.