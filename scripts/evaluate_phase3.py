"""Phase 3 — Model Evaluation (no retraining).

Consumes Phase 2 artifacts:
  models/phase2_v1/{models.pkl, features.parquet, split_metadata.json}
  data/processed/hi_small_v1/labels.parquet
Produces, under reports/phase3/:
  pr_curves.csv, pr_curve_<model>.png, confusion_matrices.json,
  confusion_<model>.png, threshold_sensitivity.csv, analyst_capacity.csv,
  feature_importance.csv, class_distribution.json, model_comparison.csv,
  phase3_report.md

Rules honoured:
- Thresholds are selected on VALIDATION only; TEST is final evaluation only.
- No model is retrained; saved Phase 2 models are reused.
- Feature importance is NOT a causal explanation (documented).
"""
from __future__ import annotations

import json
import os
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve

import features as F  # noqa: E402
import split as S  # noqa: E402

ART = os.path.join("models", "phase2_v1")
BASE = os.path.join("data", "processed", "hi_small_v1")
OUT = os.path.join("reports", "phase3")
SEED = 42


# ---- pure evaluation functions (unit-tested) ------------------------------
def confusion_counts(y, pred):
    y = np.asarray(y); pred = np.asarray(pred)
    tp = int(((y == 1) & (pred == 1)).sum())
    tn = int(((y == 0) & (pred == 0)).sum())
    fp = int(((y == 0) & (pred == 1)).sum())
    fn = int(((y == 1) & (pred == 0)).sum())
    return tn, fp, fn, tp


def prf(y, pred):
    tn, fp, fn, tp = confusion_counts(y, pred)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return precision, recall, f1


def precision_at_k(y, scores, k):
    y = np.asarray(y); scores = np.asarray(scores)
    k = min(k, len(y))
    order = np.argsort(-scores, kind="stable")[:k]
    tp = int((y[order] == 1).sum())
    precision = tp / k if k else 0.0
    recall = tp / int((y == 1).sum()) if (y == 1).any() else 0.0
    return {"k": int(k), "tp": tp, "precision": precision, "recall": recall,
            "total_alerts": int(k)}


def threshold_sensitivity(y, scores, thresholds):
    rows = []
    for t in thresholds:
        pred = (np.asarray(scores) >= t).astype(int)
        tn, fp, fn, tp = confusion_counts(y, pred)
        p, r, f = prf(y, pred)
        rows.append({"threshold": float(t), "precision": p, "recall": r, "f1": f,
                     "tp": tp, "fp": fp, "tn": tn, "fn": fn,
                     "total_alerts": int((pred == 1).sum())})
    return rows


def pr_curve_data(y, scores):
    prec, rec, thr = precision_recall_curve(y, scores)
    return prec, rec, thr


def best_val_threshold(y_val, p_val):
    prec, rec, thr = precision_recall_curve(y_val, p_val)
    f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = int(np.argmax(f1))
    return float(thr[i]) if i < len(thr) else 0.5


# ---- main ----------------------------------------------------------------
def main():
    import pickle
    os.makedirs(OUT, exist_ok=True)

    feats = pd.read_parquet(os.path.join(ART, "features.parquet"))
    labels = pd.read_parquet(os.path.join(BASE, "labels.parquet"))
    df = feats.merge(labels, on="txn_id", how="left")
    if df["is_laundering"].isna().any():
        raise ValueError("label join produced nulls")
    y = df["is_laundering"].to_numpy().astype(int)

    splits = S.temporal_split(df)
    yv, yt = y[splits["val_mask"]], y[splits["test_mask"]]

    with open(os.path.join(ART, "models.pkl"), "rb") as f:
        art = pickle.load(f)
    pre, models = art["preprocessor"], art["models"]

    X = df[F.FEATURE_COLS]
    Xv = pre.transform(X[splits["val_mask"]]).astype("float32")
    Xt = pre.transform(X[splits["test_mask"]]).astype("float32")

    # ---- class distribution / shift ----
    dist = {"boundaries": {"train_end": str(splits["train_end"]),
                           "val_end": str(splits["val_end"]),
                           "buffer": str(splits["buffer"])},
            "splits": S.summarize(splits, y)}
    # daily positive rate around the test window
    ts = pd.to_datetime(df["timestamp"])
    daily = pd.DataFrame({"date": ts.dt.normalize(), "y": y})
    daily = daily.groupby("date")["y"].agg(["size", "sum"])
    daily["pos_rate"] = daily["sum"] / daily["size"]
    dist["daily"] = daily.reset_index().astype({"date": str}).to_dict("records")
    with open(os.path.join(OUT, "class_distribution.json"), "w") as f:
        json.dump(dist, f, indent=2)

    # ---- per-model evaluation ----
    pr_rows, sens_rows, cap_rows, imp_rows = [], [], [], []
    comparison, conf_all = [], {}
    thresholds_grid = list(np.round(np.arange(0.05, 1.0, 0.05), 3))
    capacities = [100, 500, 1000, 5000, 10000]

    for name, model in models.items():
        pv = model.predict_proba(Xv)[:, 1]
        pt = model.predict_proba(Xt)[:, 1]
        thr = best_val_threshold(yv, pv)  # VALIDATION-selected threshold

        # PR curve (test)
        prec, rec, thrs = pr_curve_data(yt, pt)
        for p, r, t in zip(prec, rec, thrs):
            pr_rows.append({"model": name, "threshold": float(t),
                            "precision": float(p), "recall": float(r)})
        plt.figure()
        plt.plot(rec, prec)
        plt.xlabel("Recall"); plt.ylabel("Precision")
        plt.title(f"PR curve (test) — {name}")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT, f"pr_curve_{name}.png"), dpi=100)
        plt.close()

        # confusion at val threshold (test)
        pred = (pt >= thr).astype(int)
        tn, fp, fn, tp = confusion_counts(yt, pred)
        p, r, f1 = prf(yt, pred)
        conf_all[name] = {"threshold": thr, "tn": tn, "fp": fp, "fn": fn, "tp": tp,
                          "precision": p, "recall": r, "f1": f1,
                          "total_alerts": int((pred == 1).sum())}
        plt.figure()
        plt.imshow([[tn, fp], [fn, tp]], cmap="Blues")
        plt.xticks([0, 1], ["pred0", "pred1"]); plt.yticks([0, 1], ["true0", "true1"])
        plt.title(f"Confusion (test, thr={thr:.3f}) — {name}")
        plt.tight_layout()
        plt.savefig(os.path.join(OUT, f"confusion_{name}.png"), dpi=100)
        plt.close()

        # threshold sensitivity (test)
        for row in threshold_sensitivity(yt, pt, thresholds_grid + [thr]):
            sens_rows.append({"model": name, **row})

        # analyst capacity (test)
        for k in capacities:
            cap_rows.append({"model": name, **precision_at_k(yt, pt, k)})

        # feature importance (XGBoost only; importance != causal)
        if name == "xgboost":
            names = pre.get_feature_names_out()
            for fn_, imp in zip(names, model.feature_importances_):
                imp_rows.append({"feature": fn_, "importance": float(imp)})

        comparison.append({"model": name, "threshold": thr,
                           "precision": p, "recall": r, "f1": f1,
                           "total_alerts": int((pred == 1).sum()),
                           "tp": tp, "fp": fp, "fn": fn, "tn": tn})

    pd.DataFrame(pr_rows).to_csv(os.path.join(OUT, "pr_curves.csv"), index=False)
    with open(os.path.join(OUT, "confusion_matrices.json"), "w") as f:
        json.dump(conf_all, f, indent=2)
    pd.DataFrame(sens_rows).to_csv(os.path.join(OUT, "threshold_sensitivity.csv"), index=False)
    pd.DataFrame(cap_rows).to_csv(os.path.join(OUT, "analyst_capacity.csv"), index=False)
    imp = pd.DataFrame(imp_rows).sort_values("importance", ascending=False)
    imp.to_csv(os.path.join(OUT, "feature_importance.csv"), index=False)
    comp = pd.DataFrame(comparison).sort_values("f1", ascending=False)
    comp.to_csv(os.path.join(OUT, "model_comparison.csv"), index=False)

    # ---- markdown report ----
    md = ["# Phase 3 Evaluation Report — phase2_v1 models\n",
          "> Dataset is synthetic; metrics describe simulated typologies only.\n",
          "## Class distribution / temporal shift\n",
          f"- train_end={dist['boundaries']['train_end']} val_end={dist['boundaries']['val_end']} buffer={dist['boundaries']['buffer']}",
          "## Model comparison (test, validation-selected thresholds)\n",
          "| model | thr | prec | rec | F1 | alerts | TP | FP | FN | TN |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in comparison:
        md.append(f"| {r['model']} | {r['threshold']:.3f} | {r['precision']:.4f} | "
                  f"{r['recall']:.4f} | {r['f1']:.4f} | {r['total_alerts']} | "
                  f"{r['tp']} | {r['fp']} | {r['fn']} | {r['tn']} |")
    md.append("\n## Top-10 XGBoost feature importances (importance ≠ causal)\n")
    for _, r in imp.head(10).iterrows():
        md.append(f"- {r['feature']}: {r['importance']:.4f}")
    with open(os.path.join(OUT, "phase3_report.md"), "w") as f:
        f.write("\n".join(md))

    print(json.dumps({"status": "PASS", "comparison": comparison}, indent=2))


if __name__ == "__main__":
    main()