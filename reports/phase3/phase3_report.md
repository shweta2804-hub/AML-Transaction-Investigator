# Phase 3 Evaluation Report — phase2_v1 models

> Dataset is synthetic; metrics describe simulated typologies only.

## Class distribution / temporal shift

- train_end=2022-09-07 14:55:00 val_end=2022-09-09 03:16:00 buffer=0 days 01:00:00
## Model comparison (test, validation-selected thresholds)

| model | thr | prec | rec | F1 | alerts | TP | FP | FN | TN |
|---|---|---|---|---|---|---|---|---|---|
| logreg | 0.955 | 0.0126 | 0.5918 | 0.0248 | 72382 | 915 | 71467 | 631 | 662198 |
| random_forest | 0.951 | 0.1719 | 0.2122 | 0.1899 | 1908 | 328 | 1580 | 1218 | 732085 |
| xgboost | 0.981 | 0.2097 | 0.3603 | 0.2651 | 2656 | 557 | 2099 | 989 | 731566 |

## Top-10 XGBoost feature importances (importance ≠ causal)

- cat__payment_format_ACH: 0.3205
- cat__payment_format_Credit Card: 0.0707
- cat__payment_format_Cash: 0.0676
- cat__payment_format_Reinvestment: 0.0623
- num__sender_prior_count: 0.0519
- cat__payment_format_Cheque: 0.0481
- num__currency_match: 0.0376
- cat__payment_currency_Bitcoin: 0.0215
- num__sender_prior_sameday_count: 0.0212
- cat__payment_format_Bitcoin: 0.0208