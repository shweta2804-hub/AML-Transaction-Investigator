# Phase 5 — Anomaly Detection (Implementation & Results)

**Status:** DONE — unsupervised detectors trained (no labels in training), evaluated vs Phase 2 XGBoost. Docker image `aml-py4`. Tests: 8 passed.
**Inputs (immutable):** Phase 2 `features.parquet` + `split_metadata.json`, Phase 1 `labels.parquet`, Phase 2 `models.pkl` (XGBoost reuse), Phase 3 `model_comparison.csv`.
**Outputs:** `models/phase5_v1/{preproc.pkl, models.pkl, run_metadata.json}`, `reports/phase5/{model_comparison.csv, eval.json, threshold_sensitivity.csv, precision_at_k.csv, pr_curves.csv, pr_curve_*.png, confusion_*.png, alert_overlap.json, feature_docs.json}`.

> Synthetic data; metrics do not represent real-world AML performance.

## 1. Feature preparation
- Reused Phase 2 `FEATURE_COLS` (19 numeric + 3 categorical one-hot). Excluded `txn_id`, `is_laundering`, `is_duplicate`, account/bank ids, `timestamp`.
- Preprocessing (median impute + standard scale numeric, one-hot categorical) fit on **TRAIN only**; float32.
- No future info; txn_id order preserved.

## 2. Models
- **IsolationForest** (100 trees, full train).
- **LocalOutlierFactor** (novelty, k=20) on a bounded **100k** train sample (full 3.5M infeasible in 7.6 GiB).
- **Robust z-score** (median/IQR, max over features) baseline.
- Score direction normalized: **higher = more suspicious** (negated sklearn decision scores).
- Threshold chosen on **validation** (max F1); test evaluated once.

## 3. Results (test, validation thresholds)
| model | prec | rec | F1 | PR-AUC | ROC-AUC | alerts |
|---|---|---|---|---|---|---|
| isolation_forest | 0.0025 | 0.375 | 0.0050 | 0.0023 | 0.557 | 228,841 |
| local_outlier_factor | 0.0021 | 1.000 | 0.0042 | 0.0030 | 0.604 | 735,097 |
| robust_zscore | 0.0024 | 1.000 | 0.0049 | 0.0025 | 0.564 | 633,635 |
| **xgboost (phase2)** | 0.2097 | 0.360 | 0.2651 | 0.1769 | 0.9824 | 2,656 |

Anomaly detectors are **near-random** (ROC-AUC 0.56–0.60) and produce huge alert volumes; XGBoost is far superior. Threshold tuning on imbalanced validation drove degenerate thresholds (LOF/robust flag almost everything).

## 4. Complementarity (IsolationForest vs XGBoost, test)
- XGB alerts 2,656; anomaly alerts 228,841; intersection 750.
- True positives: XGB 557, anomaly 580, intersection 146.
- **only-anomaly TP = 434**, only-XGB TP = 411; union recall **0.641** (vs XGB 0.360) at 230,747 alerts.
- **Interpretation:** anomaly flags some positives XGBoost misses (tp_only_anomaly>0), but at ~229k alerts the cost is prohibitive. This is **statistical overlap**, not evidence of practical complementarity.

## 5. Resource usage
- Preprocess ~49s; model fit+score ~525s; peak within 7.6 GiB (float32, bounded LOF sample). Features cached in Phase 2.

## 6. Limitations
- Synthetic, short, front-loaded data; heavy imbalance.
- LOF bounded to 100k sample (sampling limitation documented).
- Anomaly scores are unsupervised; near-random ranking here.
- No deep anomaly models (per scope).

## 7. Commands
```
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/tests:/app/tests" -w /app aml-py4 \
  sh -c "python -m pytest -q tests/test_phase5.py"
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/data:/app/data" \
  -v "<proj>/models:/app/models" -v "<proj>/reports:/app/reports" -w /app aml-py4 \
  sh -c "python scripts/train_anomaly_phase5.py"
```