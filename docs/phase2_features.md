# Phase 2 — Feature Engineering & Tabular ML (Implementation & Results)

**Status:** DONE — executed in the verified Docker `python:3.11-slim` (image `aml-py2`).
**Run id:** `phase2_v1` | **Seed:** 42
**Inputs (read-only):** `data/processed/hi_small_v1/{transactions_clean,labels,accounts_clean}.parquet`
**Outputs:** `models/phase2_v1/{features.parquet,models.pkl,feature_definitions.json,split_metadata.json}`,
`reports/phase2_{report.md,eval_results.json,eval_results.csv}`

> Dataset is **synthetic**; all metrics describe simulated typologies only and do not represent real-world banking performance.

---

## 1. Files

| File | Role |
|---|---|
| `scripts/features.py` | Causal feature engineering (single coherent implementation). |
| `scripts/split.py` | Chronological quantile split + buffer. |
| `scripts/train_phase2.py` | Train LR/RF/XGB, evaluate, persist artifacts + reports. |
| `scripts/requirements_phase2.txt` | Pinned deps. |
| `scripts/Dockerfile.phase2` | Reusable image with deps baked in. |
| `tests/test_phase2.py` | 11 unit tests. |

## 2. Feature definitions (all causal)

Grouping keys (never emitted): sender `(from_bank, from_account)`, receiver `(to_bank, to_account)`.

Numeric:
- `amount_received`, `amount_paid`, `log_amount_received`=log1p, `log_amount_paid`=log1p.
- `amount_ratio` = amount_received/amount_paid **only when** `payment_currency == receiving_currency`; else **NaN** (imputed at preprocessing with a train-fitted median). `currency_match` flag preserves the signal.
- `hour`, `day`, `dayofweek` from timestamp.
- Strict historical (timestamp **strictly < T**; same-timestamp rows form one batch and never contribute to each other):
  - `sender_prior_count/sum/mean` (amount_paid per sender identity).
  - `sender_prior_sameday_count` (velocity proxy, same calendar day).
  - `receiver_prior_count/sum/mean` (amount_received per receiver identity).
  - `receiver_prior_sameday_count`.
  - `from_bank_prior_count`, `to_bank_prior_count` (strict).

Categorical (one-hot, low cardinality): `payment_format`, `payment_currency`, `receiving_currency`.

Excluded from features: `is_laundering` (label), `is_duplicate` (quality only), `txn_id`, and all grouping identifiers.

## 3. Temporal split (justified alternative)

The dataset is front-loaded (99.9% of rows between 2022-09-01 and 2022-09-10; 2022-09-11..18 hold only a few hundred rows). A calendar-span split leaves val/test tiny and unreliable, so we split by **timestamp quantiles** (chronological, not random):
- train = earliest 70% (n=3,554,957; pos=2,856)
- val = next 15% (n=742,065; pos=735)
- test = latest 15% (n=735,211; pos=1,546)
- buffer (excluded) = 1h gap between splits (n=46,112)
Cutoffs: train_end=2022-09-07 14:55, val_end=2022-09-09 03:16.

## 4. Models & imbalance handling

- LogisticRegression (`class_weight='balanced'`).
- RandomForest (`class_weight='balanced'`, bootstrap `max_samples=0.5`, float32, 60 trees) for memory.
- XGBoost (`scale_pos_weight = neg/pos`, hist).
Preprocessing (median impute + scale, one-hot) fit on **train only**. Threshold chosen on **validation** (max F1), applied to test.

## 5. Actual results (test set)

| model | thr | prec | rec | F1 | PR-AUC | ROC-AUC | FP | FP-rate |
|---|---|---|---|---|---|---|---|---|
| logreg | 0.955 | 0.0126 | 0.5918 | 0.0248 | 0.0111 | 0.9070 | 71,467 | 0.0974 |
| random_forest | 0.951 | 0.1719 | 0.2122 | 0.1899 | 0.1120 | 0.9769 | 1,580 | 0.0022 |
| xgboost | 0.981 | 0.2097 | 0.3603 | 0.2651 | 0.1769 | 0.9824 | 2,099 | 0.0029 |

XGBoost is strongest on PR-AUC/F1 on this synthetic test split; this is **not** a real-world claim. Threshold selection used validation only.

## 6. Reproducibility

- Seed 42; pinned versions (Python 3.11.18, pandas 3.1.2, numpy 2.4.6, scikit-learn 1.9.1, xgboost 3.2.0) in `split_metadata.json`.
- Features cached to `features.parquet` so an interrupted training run does not rebuild them.
- Commands:
  ```
  docker build -f scripts/Dockerfile.phase2 -t aml-py2 .
  docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/tests:/app/tests" -w /app aml-py2 \
    sh -c "python -m pytest -q tests/test_phase2.py"
  docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/data:/app/data" \
    -v "<proj>/reports:/app/reports" -v "<proj>/models:/app/models" -w /app aml-py2 \
    sh -c "python scripts/train_phase2.py"
  ```

## 7. Tests (11 passed)

Composite identity, same-timestamp batch exclusion, strictly-earlier cumulative, same-day history, currency mismatch, unique ids/order/determinism, leakage exclusion, temporal split order/disjoint, split counts, model determinism.

## 8. Limitations

- Synthetic data; metrics are not real-world.
- Front-loaded timestamps force a quantile split; a calendar 3-way split is impractical (reported).
- RF uses bootstrap subsampling + float32 for memory; results are a valid but resource-constrained baseline.
- No calibration/hybrid/graph yet (later phases).