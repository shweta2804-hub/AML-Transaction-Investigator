# Phase 4 GraphSAGE Evaluation — phase4_v1

> Synthetic data; metrics do not represent real-world AML performance.

## Graph

- nodes=515,088 train-graph edges=3,554,957 (val=742,065 test=735,211)
## GraphSAGE (test, validation threshold)

- thr=0.948 prec=0.0601 recall=0.1902 F1=0.0913 PR-AUC=0.0326 ROC-AUC=0.7877 alerts=4891
## vs Phase 2 XGBoost (test)

- xgboost F1=0.2651 PR-AUC=0.1769 alerts=2656

Prediction unit = transaction (edge) for both; same test population.