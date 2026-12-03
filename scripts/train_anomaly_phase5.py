"""Phase 5 — Train & evaluate unsupervised anomaly detectors (no label training).

Reuses Phase 2 features + split (immutable). Fits preprocessing on TRAIN only.
Models: IsolationForest, LocalOutlierFactor (novelty, bounded sample), robust
median/IQR baseline. Score direction: higher = more suspicious. Threshold from
VALIDATION (max F1); TEST evaluated once. Compares to Phase 2 XGBoost and runs
alert-overlap/complementarity analysis.
"""
from __future__ import annotations

import json
import os
import pickle
import time

import numpy as np
import pandas as pd

import anomaly_phase5 as A
import features as F
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             f1_score, precision_recall_curve, precision_score,
                             recall_score, roc_auc_score)
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor

ART = os.path.join("models", "phase5_v1")
OUT = os.path.join("reports", "phase5")
P2 = os.path.join("models", "phase2_v1")
BASE = os.path.join("data", "processed", "hi_small_v1")
SEED = 42
LOF_SAMPLE = 100_000
np.random.seed(SEED)


def metrics(y, score, thr):
    pred = (score >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"threshold": float(thr), "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)),
            "f1": float(f1_score(y, pred, zero_division=0)),
            "pr_auc": float(average_precision_score(y, score)),
            "roc_auc": float(roc_auc_score(y, score)),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
            "total_alerts": int((pred == 1).sum())}


def best_threshold(y, score):
    prec, rec, thr = precision_recall_curve(y, score)
    f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = int(np.argmax(f1))
    return float(thr[i]) if i < len(thr) else 0.5


def main():
    t0 = time.time()
    os.makedirs(ART, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    feats = pd.read_parquet(os.path.join(P2, "features.parquet"))
    labels = pd.read_parquet(os.path.join(BASE, "labels.parquet"))
    y = pd.Series(labels["is_laundering"].to_numpy(),
                  index=labels["txn_id"]).loc[feats["txn_id"]].to_numpy().astype(int)
    with open(os.path.join(P2, "split_metadata.json")) as f:
        meta = json.load(f)
    ts = pd.to_datetime(feats["timestamp"])
    tr = (ts <= pd.Timestamp(meta["train_end"])).to_numpy()
    ve = pd.Timestamp(meta["val_end"]); be = pd.Timedelta(meta["buffer"])
    va = ((ts > pd.Timestamp(meta["train_end"]) + be) & (ts <= ve)).to_numpy()
    te = (ts > ve + be).to_numpy()
    print(f"[{time.time()-t0:.1f}s] train={tr.sum():,} val={va.sum():,} test={te.sum():,}",
          flush=True)

    X = A.select_features(feats)
    pre = A.build_preprocessor()
    Xtr = pre.fit_transform(X[tr]).astype(np.float32)   # TRAIN-only fit
    Xva = pre.transform(X[va]).astype(np.float32)
    Xte = pre.transform(X[te]).astype(np.float32)
    ytr, yva, yte = y[tr], y[va], y[te]
    print(f"[{time.time()-t0:.1f}s] preprocessed {Xtr.shape} (train-only fit)", flush=True)

    # ---- models ----
    rng = np.random.RandomState(SEED)
    lof_idx = rng.choice(len(ytr), min(LOF_SAMPLE, len(ytr)), replace=False)

    iso = IsolationForest(n_estimators=100, random_state=SEED, n_jobs=2)
    iso.fit(Xtr)
    lof = LocalOutlierFactor(n_neighbors=20, novelty=True)
    lof.fit(Xtr[lof_idx])

    s_iso_va = A.anomaly_from_decision(iso.decision_function(Xva))
    s_iso_te = A.anomaly_from_decision(iso.decision_function(Xte))
    s_lof_va = A.anomaly_from_decision(lof.decision_function(Xva))
    s_lof_te = A.anomaly_from_decision(lof.decision_function(Xte))
    s_rob_va = A.robust_zscore(Xtr, Xva)
    s_rob_te = A.robust_zscore(Xtr, Xte)
    print(f"[{time.time()-t0:.1f}s] models fit + scored", flush=True)

    models = {"isolation_forest": (s_iso_va, s_iso_te),
              "local_outlier_factor": (s_lof_va, s_lof_te),
              "robust_zscore": (s_rob_va, s_rob_te)}

    results, sens, caps, pr_rows = {}, [], [], []
    for name, (sva, ste) in models.items():
        thr = best_threshold(yva, sva)  # VALIDATION only
        results[name] = metrics(yte, ste, thr)
        for t in list(np.round(np.arange(0.0, 1.0, 0.05), 3)) + [thr]:
            pred = (ste >= t).astype(int)
            tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
            sens.append({"model": name, "threshold": float(t),
                         "precision": float(precision_score(yte, pred, zero_division=0)),
                         "recall": float(recall_score(yte, pred, zero_division=0)),
                         "f1": float(f1_score(yte, pred, zero_division=0)),
                         "tp": int(tp), "fp": int(fp), "total_alerts": int((pred == 1).sum())})
        for k in (100, 500, 1000):
            caps.append({"model": name, **A.precision_at_k(yte, ste, k)})
        prec, rec, _ = precision_recall_curve(yte, ste)
        for p, r in zip(prec, rec):
            pr_rows.append({"model": name, "precision": float(p), "recall": float(r)})

    # ---- XGBoost baseline (reuse Phase 2 model; no retrain) ----
    with open(os.path.join(P2, "models.pkl"), "rb") as f:
        art = pickle.load(f)
    xgb = art["models"]["xgboost"]; xpre = art["preprocessor"]
    Xte_x = xpre.transform(X[te]).astype(np.float32)
    p_xgb = xgb.predict_proba(Xte_x)[:, 1]
    xgb_thr = 0.9813669323921204  # Phase 3 validation-selected threshold
    xgb_alert = (p_xgb >= xgb_thr)
    iso_thr = results["isolation_forest"]["threshold"]
    iso_alert = (s_iso_te >= iso_thr)
    overlap = A.overlap_counts(yte, xgb_alert, iso_alert)

    # ---- persist ----
    with open(os.path.join(ART, "preproc.pkl"), "wb") as f:
        pickle.dump(pre, f)
    with open(os.path.join(ART, "models.pkl"), "wb") as f:
        pickle.dump({"isolation_forest": iso, "lof": lof, "lof_sample_idx": lof_idx,
                     "xgb_threshold": xgb_thr}, f)
    with open(os.path.join(ART, "run_metadata.json"), "w") as f:
        json.dump({"seed": SEED, "lof_sample": LOF_SAMPLE, "n_train": int(tr.sum()),
                   "n_val": int(va.sum()), "n_test": int(te.sum()),
                   "feature_cols": A.FEATURE_COLS, "excluded": sorted(A.EXCLUDED_FEATURES),
                   "versions": {"python": "3.11.18", "sklearn": __import__("sklearn").__version__}}, f, indent=2)
    pd.DataFrame(results).T.to_csv(os.path.join(OUT, "model_comparison.csv"))
    with open(os.path.join(OUT, "eval.json"), "w") as f:
        json.dump(results, f, indent=2)
    pd.DataFrame(sens).to_csv(os.path.join(OUT, "threshold_sensitivity.csv"), index=False)
    pd.DataFrame(caps).to_csv(os.path.join(OUT, "precision_at_k.csv"), index=False)
    pd.DataFrame(pr_rows).to_csv(os.path.join(OUT, "pr_curves.csv"), index=False)
    with open(os.path.join(OUT, "alert_overlap.json"), "w") as f:
        json.dump(overlap, f, indent=2)
    with open(os.path.join(OUT, "feature_docs.json"), "w") as f:
        json.dump({"used_numeric": A.NUM_COLS, "used_categorical_onehot": A.CAT_COLS,
                   "excluded": sorted(A.EXCLUDED_FEATURES),
                   "impute": "median (train)", "scale": "standard (train)"}, f, indent=2)

    print(json.dumps({"status": "PASS", "results": results, "overlap": overlap}, indent=2),
          flush=True)


if __name__ == "__main__":
    main()