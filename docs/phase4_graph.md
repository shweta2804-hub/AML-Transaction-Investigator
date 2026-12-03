# Phase 4 — Graph Analytics & GraphSAGE (Implementation & Results)

**Status:** DONE — built graph, trained a bounded 1-layer GraphSAGE, evaluated vs Phase 2 XGBoost. Docker image `aml-py4` (torch 2.15.0+cpu). Tests: 7 passed.
**Inputs (immutable):** Phase 1 parquet, Phase 2 `features.parquet` + `split_metadata.json`, Phase 3 `model_comparison.csv`.
**Outputs:** `models/phase4_v1/{graph_cache.npz, graph_statistics.json, model.pt, run_metadata.json}`, `reports/phase4/{phase4_report.md, eval.json, comparison.csv}`.

> Synthetic data; metrics do not represent real-world AML performance.

## 1. Graph design
- **Node** = composite `(bank_id, account_number)` → sender `(from_bank, from_account)`, receiver `(to_bank, to_account)`. 515,088 unique nodes.
- **Edge** = directed sender→receiver, one per transaction (5,078,345 total; 3,554,957 in the train graph).
- **Node attributes:** log out-degree, log in-degree, log total sent, log total received, seen flag (train graph only).
- **Edge attributes (causal, no label/ids):** amounts, log amounts, currency-aware amount_ratio, currency_match, hour/day/dayofweek, sender/receiver prior counts, **prior_out_degree**, **prior_in_degree** (strictly historical).
- **Prediction target / scoring unit:** the transaction (edge), binary `is_laundering` — same unit and test population as Phase 2.

## 2. Graph analytics (`graph_statistics.json`)
- nodes 515,088; train-graph edges 3,554,957; avg degree 6.90; max out-degree 112,947; max in-degree 545.
- Split counts/positives match Phase 2 exactly (train 2,856 pos; val 735; test 1,546).

## 3. GraphSAGE
- 1-layer mean-aggregation GraphSAGE → edge MLP over `concat(h_u, h_v, edge_feat)`.
- Strictly-historical neighbor sampling: for a target at time T, only edges with time **< T** are used, so the target edge and same-timestamp edges are auto-excluded. Val/test edges never enter the train graph.
- Resource-bounded: 150,000 train target edges (subsample), precomputed neighbors, 2 torch threads, float32. Precompute ~211s; 3 epochs ~1s.

## 4. Leakage safeguards (tested)
- Train graph uses only train-period edges. `test_target_edge_excluded_via_strict_time`, `test_same_timestamp_excluded`, `test_vectorized_prior_counts`, `test_edge_feature_safety`, `test_composite_identity_distinct_banks`, `test_build_csr_and_prior_strict`, `test_node_features_shape` — 7 passed.

## 5. Results (test, validation threshold 0.948)
| model | prec | rec | F1 | PR-AUC | ROC-AUC | alerts |
|---|---|---|---|---|---|---|
| GraphSAGE (phase4) | 0.0601 | 0.1902 | 0.0913 | 0.0326 | 0.7877 | 4,891 |
| XGBoost (phase2) | 0.2097 | 0.3603 | 0.2651 | 0.1769 | 0.9824 | 2,656 |

**Finding:** GraphSAGE does **not** beat the tabular XGBoost baseline on this bounded, resource-constrained setup. Graph structure alone adds limited signal here (likely due to the 1-layer model, 150k-edge subsample, and cold-start for unseen nodes). This is a valid negative result, not a real-world claim.

## 6. Limitations
- Synthetic, short, front-loaded data; heavy imbalance.
- Bounded subgraph (150k train targets) and 1-layer model for the 7.6 GiB limit; full-batch GraphSAGE was not run.
- Cold-start nodes (val/test accounts unseen in train) get zero features.
- Impurity/degree-based signals are not causal.

## 7. Commands
```
docker build -f scripts/Dockerfile.phase4 -t aml-py4 .
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/tests:/app/tests" -w /app aml-py4 \
  sh -c "python -m pytest -q tests/test_phase4.py"
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/data:/app/data" \
  -v "<proj>/models:/app/models" -w /app aml-py4 sh -c "python scripts/graph_phase4.py"
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/data:/app/data" \
  -v "<proj>/models:/app/models" -v "<proj>/reports:/app/reports" -w /app aml-py4 \
  sh -c "python scripts/train_graphsage.py"
```