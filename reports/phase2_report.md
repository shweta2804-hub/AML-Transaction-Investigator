# Phase 2 Evaluation Report — phase2_v1

**Seed:** 42 | **Run:** phase2_v1

> Dataset is synthetic; metrics describe simulated typologies only.

## Split counts (chronological, buffer=0 days 01:00:00)

- train: n=3,554,957 pos=2,856 neg=3,552,101 pos_rate=0.0008
- val: n=742,065 pos=735 neg=741,330 pos_rate=0.0010
- test: n=735,211 pos=1,546 neg=733,665 pos_rate=0.0021
- buffer (excluded): n=46,112

## Metrics

| model | split | thr | prec | rec | F1 | PR-AUC | ROC-AUC | FP | FP-rate | TP | FN | TN |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| logreg | validation | 0.955 | 0.0084 | 0.3932 | 0.0164 | 0.0068 | 0.9235 | 34262 | 0.0462 | 289 | 446 | 707068 |
| logreg | test | 0.955 | 0.0126 | 0.5918 | 0.0248 | 0.0111 | 0.9070 | 71467 | 0.0974 | 915 | 631 | 662198 |
| random_forest | validation | 0.951 | 0.1017 | 0.2041 | 0.1357 | 0.0565 | 0.9711 | 1325 | 0.0018 | 150 | 585 | 740005 |
| random_forest | test | 0.951 | 0.1719 | 0.2122 | 0.1899 | 0.1120 | 0.9769 | 1580 | 0.0022 | 328 | 1218 | 732085 |
| xgboost | validation | 0.981 | 0.1478 | 0.3333 | 0.2048 | 0.1140 | 0.9776 | 1413 | 0.0019 | 245 | 490 | 739917 |
| xgboost | test | 0.981 | 0.2097 | 0.3603 | 0.2651 | 0.1769 | 0.9824 | 2099 | 0.0029 | 557 | 989 | 731566 |