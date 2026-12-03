"""Phase 2 runner: feature engineering -> temporal split -> train LR/RF/XGB ->
evaluate on validation & test -> persist artifacts + reports.

Reproducible: fixed SEED; preprocessing fit on TRAIN only; threshold chosen on
VALIDATION only. No synthetic-data result is a real-world performance claim.
"""
from __future__ import annotations

import json
import os
import pickle
import platform
import time

import numpy as np
import pandas as pd
import sklearn
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score, precision_recall_curve,
    precision_score, recall_score, roc_auc_score,
)
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import features as F
import split as S

SEED = 42
RUN_ID = "phase2_v1"
BASE = os.path.join("data", "processed", "hi_small_v1")
ART_DIR = os.path.join("models", RUN_ID)
REP_DIR = "reports"

np.random.seed(SEED)


def load_data():
    tx = pd.read_parquet(os.path.join(BASE, "transactions_clean.parquet"),
                         columns=F.BASE_COLS)
    lab = pd.read_parquet(os.path.join(BASE, "labels.parquet"))
    df = tx.merge(lab, on="txn_id", how="left")
    if df["is_laundering"].isna().any():
        raise ValueError("label join produced nulls")
    df["is_laundering"] = df["is_laundering"].astype("int8")
    return df


def build_preprocessor():
    # amount_ratio is NaN for mismatched currencies -> median-imputed (train fit)
    return ColumnTransformer([
        ("num", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), F.NUM_COLS),
        ("cat", OneHotEncoder(handle_unknown="ignore"), F.CAT_COLS),
    ])


def metrics(y, proba, thr):
    pred = (proba >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "n": int(len(y)),
        "positives": int((y == 1).sum()),
        "negatives": int((y == 0).sum()),
        "threshold": float(thr),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "pr_auc": float(average_precision_score(y, proba)),
        "roc_auc": float(roc_auc_score(y, proba)),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
        "fp_count": int(fp),
        "fp_rate": float(fp / (fp + tn)) if (fp + tn) else 0.0,
    }


def best_val_threshold(y_val, p_val):
    prec, rec, thr = precision_recall_curve(y_val, p_val)
    f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = int(np.argmax(f1))
    # precision_recall_curve thresholds are length-1 shorter; guard
    t = thr[i] if i < len(thr) else 0.5
    return float(t)


def main():
    t0 = time.time()
    os.makedirs(ART_DIR, exist_ok=True)
    os.makedirs(REP_DIR, exist_ok=True)

    df = load_data()
    print(f"[{time.time()-t0:.1f}s] loaded {len(df):,} rows", flush=True)
    feat_path = os.path.join(ART_DIR, "features.parquet")
    if os.path.exists(feat_path):
        feats = pd.read_parquet(feat_path)
        print(f"[{time.time()-t0:.1f}s] loaded cached features {feats.shape}",
              flush=True)
    else:
        feats = F.build_features(df[["txn_id", "timestamp"] + F.BASE_COLS[2:]])
        feats.to_parquet(feat_path, index=False)
        print(f"[{time.time()-t0:.1f}s] features built + cached {feats.shape}",
              flush=True)
    F.assert_no_leakage(F.FEATURE_COLS)

    y = df["is_laundering"].to_numpy()
    # align y to feats order by txn_id (feats preserves df order via merges on unique key)
    y = pd.Series(y, index=df["txn_id"]).loc[feats["txn_id"]].to_numpy()

    splits = S.temporal_split(feats)
    split_summary = S.summarize(splits, y)

    X = feats[F.FEATURE_COLS]
    Xtr, Xv, Xt = X[splits["train_mask"]], X[splits["val_mask"]], X[splits["test_mask"]]
    ytr, yv, yt = y[splits["train_mask"]], y[splits["val_mask"]], y[splits["test_mask"]]

    pre = build_preprocessor()
    Xtr_p = pre.fit_transform(Xtr).astype("float32")
    Xv_p = pre.transform(Xv).astype("float32")
    Xt_p = pre.transform(Xt).astype("float32")
    print(f"[{time.time()-t0:.1f}s] preprocessed train={Xtr_p.shape} "
          f"val={Xv_p.shape} test={Xt_p.shape}", flush=True)

    neg, pos = int((ytr == 0).sum()), int((ytr == 1).sum())
    spw = neg / max(pos, 1)

    models = {
        "logreg": LogisticRegression(max_iter=100, class_weight="balanced",
                                     random_state=SEED),
        # memory/time-lean RF: bootstrap subsample + float32 + 2 jobs
        "random_forest": RandomForestClassifier(
            n_estimators=60, max_depth=10, min_samples_leaf=100,
            max_samples=0.5, class_weight="balanced",
            n_jobs=2, random_state=SEED),
        "xgboost": xgb.XGBClassifier(
            n_estimators=100, max_depth=5, learning_rate=0.1,
            subsample=0.8, colsample_bytree=0.8, tree_method="hist",
            eval_metric="logloss", scale_pos_weight=spw,
            random_state=SEED, n_jobs=2),
    }

    results = {}
    artifacts = {"preprocessor": pre, "models": {}}
    for name, model in models.items():
        ts = time.time()
        model.fit(Xtr_p, ytr)
        print(f"[{time.time()-t0:.1f}s] fit {name} ({time.time()-ts:.1f}s)", flush=True)
        artifacts["models"][name] = model
        p_val = model.predict_proba(Xv_p)[:, 1]
        p_test = model.predict_proba(Xt_p)[:, 1]
        thr = best_val_threshold(yv, p_val)
        results[name] = {
            "validation": metrics(yv, p_val, thr),
            "test": metrics(yt, p_test, thr),
        }

    # persist artifacts
    with open(os.path.join(ART_DIR, "models.pkl"), "wb") as f:
        pickle.dump(artifacts, f)

    # feature defs + split metadata
    feat_defs = {
        "numeric": F.NUM_COLS,
        "categorical_onehot": F.CAT_COLS,
        "forbidden_in_features": sorted(F.FORBIDDEN_FEATURES),
        "grouping_only": ["from_account", "to_account", "from_bank", "to_bank"],
        "historical_rule": "prior aggregates strictly before current txn "
                           "(groupby cumcount / cumsum-shift), ties by txn_id",
    }
    with open(os.path.join(ART_DIR, "feature_definitions.json"), "w") as f:
        json.dump(feat_defs, f, indent=2)

    split_meta = {
        "seed": SEED, "run_id": RUN_ID,
        "train_end": str(splits["train_end"]), "val_end": str(splits["val_end"]),
        "buffer": str(splits["buffer"]),
        "counts": split_summary,
        "versions": {
            "python": platform.python_version(),
            "pandas": pd.__version__, "numpy": np.__version__,
            "scikit-learn": sklearn.__version__, "xgboost": xgb.__version__,
        },
    }
    with open(os.path.join(ART_DIR, "split_metadata.json"), "w") as f:
        json.dump(split_meta, f, indent=2)

    # eval results
    with open(os.path.join(REP_DIR, "phase2_eval_results.json"), "w") as f:
        json.dump(results, f, indent=2)

    rows = []
    for m, d in results.items():
        for sp in ("validation", "test"):
            r = d[sp]
            rows.append({"model": m, "split": sp, **r})
    pd.DataFrame(rows).to_csv(os.path.join(REP_DIR, "phase2_eval_results.csv"), index=False)

    # markdown report
    md = [f"# Phase 2 Evaluation Report — {RUN_ID}\n",
          f"**Seed:** {SEED} | **Run:** {RUN_ID}",
          f"\n> Dataset is synthetic; metrics describe simulated typologies only.\n",
          f"## Split counts (chronological, buffer={splits['buffer']})\n"]
    for sp, c in split_summary.items():
        if sp == "buffer":
            md.append(f"- buffer (excluded): n={c['n']:,}")
        else:
            md.append(f"- {sp}: n={c['n']:,} pos={c['positives']:,} neg={c['negatives']:,} "
                      f"pos_rate={c['pos_rate']:.4f}")
    md.append("\n## Metrics\n")
    header = "| model | split | thr | prec | rec | F1 | PR-AUC | ROC-AUC | FP | FP-rate | TP | FN | TN |"
    md.append(header)
    md.append("|" + "---|" * 13)
    for m, d in results.items():
        for sp in ("validation", "test"):
            r = d[sp]
            md.append(f"| {m} | {sp} | {r['threshold']:.3f} | {r['precision']:.4f} | "
                      f"{r['recall']:.4f} | {r['f1']:.4f} | {r['pr_auc']:.4f} | "
                      f"{r['roc_auc']:.4f} | {r['fp_count']} | {r['fp_rate']:.4f} | "
                      f"{r['tp']} | {r['fn']} | {r['tn']} |")
    with open(os.path.join(REP_DIR, "phase2_report.md"), "w") as f:
        f.write("\n".join(md))

    print(json.dumps({"status": "PASS", "split_counts": split_summary,
                      "results": results}, indent=2))


if __name__ == "__main__":
    main()