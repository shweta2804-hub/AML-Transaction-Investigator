"""Phase 6 — Regenerate signals (no retrain), build hybrid strategies, evaluate.

Signals (all transaction-level, aligned by txn_id):
  - XGBoost (Phase 2 model, reused)
  - GraphSAGE (Phase 4 model, reused; neighbors recomputed strictly-historically)
  - Anomaly (Phase 5 IsolationForest, reused)
Weights/thresholds selected on VALIDATION only; TEST evaluated once.
"""
from __future__ import annotations

import json
import os
import pickle
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np
import pandas as pd
import torch

import anomaly_phase5 as A
import graph_phase4 as G
import hybrid_risk_phase6 as H
from train_graphsage import GraphSAGE, build_neigh
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_auc_score)

P2 = os.path.join("models", "phase2_v1")
P4 = os.path.join("models", "phase4_v1")
P5 = os.path.join("models", "phase5_v1")
ART = os.path.join("models", "phase6_v1")
OUT = os.path.join("reports", "phase6")
BASE = os.path.join("data", "processed", "hi_small_v1")
SEED = 42
torch.set_num_threads(2)


def eval_metrics(y, score, thr):
    pred = (score >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    p, r, f = H.prf(y, pred)
    return {"threshold": float(thr), "precision": p, "recall": r, "f1": f,
            "pr_auc": float(average_precision_score(y, score)),
            "roc_auc": float(roc_auc_score(y, score)),
            "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
            "total_alerts": int((pred == 1).sum())}


def graph_predict(meta):
    """Score all val+test edges from the saved Phase 4 model; return a
    txn_id-indexed Series (robust to cache vs features row ordering)."""
    c = np.load(os.path.join(P4, "graph_cache.npz"), allow_pickle=True)
    src, dst, ts = c["src"], c["dst"], c["time"]
    ef, nf, num_nodes, tr = c["edge_feat"], c["node_feat"], int(c["num_nodes"]), c["train_mask"]
    csr_out = G.build_csr(src[tr], dst[tr], ts[tr], ef[:, 1][tr], num_nodes)
    csr_in = G.build_csr(dst[tr], src[tr], ts[tr], ef[:, 0][tr], num_nodes)
    e_mean = np.array(meta["edge_mean"]); e_std = np.array(meta["edge_std"])
    n_mean = np.array(meta["node_mean"]); n_std = np.array(meta["node_std"])
    ef = ((ef - e_mean) / e_std).astype(np.float32)
    seen = nf[:, 4] > 0
    nf = ((nf - n_mean) / n_std).astype(np.float32); nf[~seen] = 0.0
    model = GraphSAGE(nf.shape[1], meta["hid"], ef.shape[1])
    model.load_state_dict(torch.load(os.path.join(P4, "model.pt")))
    model.eval()
    rng = np.random.RandomState(meta["seed"]); Fm = meta["F"]
    idx = np.where(c["val_mask"] | c["test_mask"])[0]
    nu = build_neigh(csr_out, src[idx], ts[idx], Fm, rng)
    nv = build_neigh(csr_in, dst[idx], ts[idx], Fm, rng)
    nft = torch.tensor(nf); eft = torch.tensor(ef)
    with torch.no_grad():
        p = torch.cat([model(nft[src[idx[i:i+1024]]], nft[dst[idx[i:i+1024]]],
                          nft[nu[i:i+1024]], nft[nv[i:i+1024]], eft[idx[i:i+1024]]).sigmoid()
                       for i in range(0, len(idx), 1024)]).numpy()
    return pd.Series(p, index=c["txn_id"][idx])


def main():
    t0 = time.time()
    os.makedirs(ART, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    feats = pd.read_parquet(os.path.join(P2, "features.parquet"))
    labels = pd.read_parquet(os.path.join(BASE, "labels.parquet"))
    txn_id = feats["txn_id"].to_numpy()
    y = pd.Series(labels["is_laundering"].to_numpy(),
                  index=labels["txn_id"]).loc[feats["txn_id"]].to_numpy().astype(int)
    meta = json.load(open(os.path.join(P2, "split_metadata.json")))
    ts = pd.to_datetime(feats["timestamp"])
    tr = (ts <= pd.Timestamp(meta["train_end"])).to_numpy()
    ve = pd.Timestamp(meta["val_end"]); be = pd.Timedelta(meta["buffer"])
    va = ((ts > pd.Timestamp(meta["train_end"]) + be) & (ts <= ve)).to_numpy()
    te = (ts > ve + be).to_numpy()
    ytr, yva, yte = y[tr], y[va], y[te]
    print(f"[{time.time()-t0:.1f}s] aligned train/val/test = {tr.sum():,}/{va.sum():,}/{te.sum():,}",
          flush=True)

    X = A.select_features(feats)
    # XGBoost
    art2 = pickle.load(open(os.path.join(P2, "models.pkl"), "rb"))
    xgb, xpre = art2["models"]["xgboost"], art2["preprocessor"]
    xgb_va = xgb.predict_proba(xpre.transform(X[va]).astype(np.float32))[:, 1]
    xgb_te = xgb.predict_proba(xpre.transform(X[te]).astype(np.float32))[:, 1]
    # GraphSAGE
    gmeta = json.load(open(os.path.join(P4, "run_metadata.json")))
    gser = graph_predict(gmeta)
    graph_va = gser.reindex(txn_id[va]).to_numpy()
    graph_te = gser.reindex(txn_id[te]).to_numpy()
    assert not np.isnan(graph_va).any() and not np.isnan(graph_te).any(), "graph txn_id misalignment"
    print(f"[{time.time()-t0:.1f}s] xgb + graph signals ready", flush=True)
    # Anomaly (IsolationForest)
    pre5 = pickle.load(open(os.path.join(P5, "preproc.pkl"), "rb"))
    m5 = pickle.load(open(os.path.join(P5, "models.pkl"), "rb"))
    iso = m5["isolation_forest"]
    anom_tr = A.anomaly_from_decision(iso.decision_function(pre5.transform(X[tr]).astype(np.float32)))
    anom_va = A.anomaly_from_decision(iso.decision_function(pre5.transform(X[va]).astype(np.float32)))
    anom_te = A.anomaly_from_decision(iso.decision_function(pre5.transform(X[te]).astype(np.float32)))
    anom_va_n = H.percentile_norm(anom_tr, anom_va)
    anom_te_n = H.percentile_norm(anom_tr, anom_te)
    print(f"[{time.time()-t0:.1f}s] anomaly signal ready", flush=True)

    # alignment assertions
    assert len(set(txn_id)) == len(txn_id), "duplicate txn_id"
    assert np.isfinite(xgb_va).all() and np.isfinite(graph_va).all() and np.isfinite(anom_va_n).all()

    comp_va = {"xgb": xgb_va, "graph": graph_va, "anom": anom_va_n}
    comp_te = {"xgb": xgb_te, "graph": graph_te, "anom": anom_te_n}

    def grid2():
        return [(w, {"xgb": w, "graph": round(1 - w, 4)}) for w in np.round(np.arange(0, 1.01, 0.1), 4)]
    def grid2a():
        return [(w, {"xgb": w, "anom": round(1 - w, 4)}) for w in np.round(np.arange(0, 1.01, 0.1), 4)]
    def grid3():
        out = []
        for a in (0, 0.25, 0.5, 0.75, 1.0):
            for b in (0, 0.25, 0.5, 0.75, 1.0):
                c = round(1 - a - b, 4)
                if c >= -1e-9:
                    out.append((None, {"xgb": a, "graph": b, "anom": max(c, 0.0)}))
        return out

    strategies = {"A_xgb": ({"xgb": 1.0}, None),
                  "D_three_equal": ({"xgb": 1/3, "graph": 1/3, "anom": 1/3}, None)}
    # B, C, E selected on validation
    def pick(cands):
        best = None
        for _, w in cands:
            s = H.weighted_combine(comp_va, w); t = H.best_threshold(yva, s)
            f = H.prf(yva, (s >= t).astype(int))[2]
            if best is None or f > best[0]:
                best = (f, w)
        return best[1]
    strategies["B_xgb_graph"] = (pick(grid2()), None)
    strategies["C_xgb_anom"] = (pick(grid2a()), None)
    strategies["E_weighted3"] = (pick(grid3()), None)

    rows, pr_rows, conf, risk_rows, alert_rows = [], [], {}, [], []
    champion = None
    for name, (w, _) in strategies.items():
        sva = H.weighted_combine(comp_va, w); ste = H.weighted_combine(comp_te, w)
        thr = H.best_threshold(yva, sva)
        m = eval_metrics(yte, ste, thr); m["model"] = name; m["weights"] = json.dumps(w)
        rows.append(m)
        for k in (100, 500, 1000):
            alert_rows.append({"model": name, **H.precision_at_k(yte, ste, k)})
        prec, rec, _ = precision_recall_curve(yte, ste)
        step = max(1, len(prec) // 2000)  # downsample to keep CSV small
        for p, r in zip(prec[::step], rec[::step]):
            pr_rows.append({"model": name, "precision": float(p), "recall": float(r)})
        pred = (ste >= thr).astype(int); tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0,1]).ravel()
        conf[name] = {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp), "threshold": thr}
        plt.figure(); plt.plot(rec, prec); plt.xlabel("Recall"); plt.ylabel("Precision")
        plt.title(f"PR (test) — {name}"); plt.tight_layout(); plt.savefig(os.path.join(OUT, f"pr_curve_{name}.png"), dpi=100); plt.close()
        plt.figure(); plt.imshow([[tn, fp], [fn, tp]], cmap="Blues"); plt.xticks([0,1],["p0","p1"]); plt.yticks([0,1],["t0","t1"])
        plt.title(f"Confusion (test) — {name}"); plt.tight_layout(); plt.savefig(os.path.join(OUT, f"confusion_{name}.png"), dpi=100); plt.close()
        # champion by validation F1
        vf = H.prf(yva, (sva >= H.best_threshold(yva, sva)).astype(int))[2]
        if champion is None or vf > champion[0]:
            champion = (vf, name, w, ste, thr)
        print(f"[{time.time()-t0:.1f}s] {name} test F1={m['f1']:.4f} alerts={m['total_alerts']}", flush=True)

    # risk categories on champion (test)
    cname = champion[1]; cw = champion[2]; ste = champion[3]
    score100 = (ste * 100).astype(np.float32)
    cats = H.assign_categories(score100)
    for c in H.CATEGORIES:
        risk_rows.append({"category": c, "count": int(cats.count(c))})

    # transaction-level parquet (champion) with explanations
    comp_te_champ = {k: comp_te[k] for k in cw}
    expl = [H.explain({k: np.array([comp_te_champ[k][i]]) for k in cw}, cw, score100[i])
            for i in range(len(ste))]
    out = pd.DataFrame({"txn_id": txn_id[te], "y": yte, "xgb": xgb_te, "graph": graph_te,
                        "anom_norm": anom_te_n, "hybrid_score": score100,
                        "category": cats,
                        "main_signal": [e["main_signal"] for e in expl],
                        "explanation": [e["explanation"] for e in expl]})
    out.to_parquet(os.path.join(ART, "transaction_scores.parquet"), index=False)

    pd.DataFrame(rows).to_csv(os.path.join(OUT, "ablation.csv"), index=False)
    pd.DataFrame(risk_rows).to_csv(os.path.join(OUT, "risk_distribution.csv"), index=False)
    pd.DataFrame(alert_rows).to_csv(os.path.join(OUT, "precision_at_k.csv"), index=False)
    pd.DataFrame(pr_rows).to_csv(os.path.join(OUT, "pr_curves.csv"), index=False)
    json.dump(conf, open(os.path.join(OUT, "confusion_matrices.json"), "w"), indent=2)
    json.dump({"champion": cname, "champion_weights": cw, "category_cuts": H.CATEGORY_CUTS,
               "note": "Weights/thresholds on validation only; test untouched for tuning."},
              open(os.path.join(OUT, "run_metadata.json"), "w"), indent=2)
    print(json.dumps({"status": "PASS", "champion": cname, "ablation": rows}, indent=2), flush=True)


if __name__ == "__main__":
    main()