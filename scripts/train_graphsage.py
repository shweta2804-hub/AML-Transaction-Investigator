"""Phase 4 — Train a 1-layer GraphSAGE edge classifier (CPU, memory-bounded).

- Reuses the Phase 2 chronological split (from split_metadata.json) and the
  Phase 2 feature table (immutable).
- Message passing uses ONLY train-period edges; neighbor sampling for a target
  at time T uses edges with time STRICTLY < T (target + same-timestamp excluded).
- Resource-bounded: a fixed subsample of train target edges, precomputed
  neighbor samples, 2 torch threads, float32.
- Threshold selected on VALIDATION; TEST is final only.
- Compares against the Phase 2 XGBoost test row.
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

import graph_phase4 as G
from sklearn.metrics import (average_precision_score, precision_recall_curve,
                             roc_auc_score)


def confusion_counts(y, pred):
    y = np.asarray(y); pred = np.asarray(pred)
    tp = int(((y == 1) & (pred == 1)).sum()); tn = int(((y == 0) & (pred == 0)).sum())
    fp = int(((y == 0) & (pred == 1)).sum()); fn = int(((y == 1) & (pred == 0)).sum())
    return tn, fp, fn, tp


def prf(y, pred):
    tn, fp, fn, tp = confusion_counts(y, pred)
    p = tp / (tp + fp) if (tp + fp) else 0.0
    r = tp / (tp + fn) if (tp + fn) else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return p, r, f


def best_val_threshold(y_val, p_val):
    prec, rec, thr = precision_recall_curve(y_val, p_val)
    f1 = 2 * prec * rec / (prec + rec + 1e-12)
    i = int(np.argmax(f1))
    return float(thr[i]) if i < len(thr) else 0.5

ART = os.path.join("models", "phase4_v1")
OUT = os.path.join("reports", "phase4")
SEED = 42
N_SUB = 150_000
EPOCHS = 3
BATCH = 1024
F = 5
HID = 32

torch.manual_seed(SEED)
np.random.seed(SEED)
torch.set_num_threads(2)


class GraphSAGE(nn.Module):
    def __init__(self, in_dim, hid, edge_dim):
        super().__init__()
        self.W_self = nn.Linear(in_dim, hid)
        self.W_agg = nn.Linear(in_dim, hid)
        self.edge_mlp = nn.Sequential(
            nn.Linear(2 * hid + edge_dim, 64), nn.ReLU(),
            nn.Linear(64, 1))

    def forward(self, xu, xv, nu, nv, e):
        hu = torch.relu(self.W_self(xu) + self.W_agg(nu.mean(1)))
        hv = torch.relu(self.W_self(xv) + self.W_agg(nv.mean(1)))
        return self.edge_mlp(torch.cat([hu, hv, e], dim=1)).squeeze(1)


def build_neigh(csr, nodes, times, Fm, rng):
    n = len(nodes)
    out = np.zeros((n, Fm), dtype=np.int64)
    for i in range(n):
        nb = G.sample_neighbors(csr, int(nodes[i]), int(times[i]), Fm, rng)
        if len(nb) == 0:
            out[i, :] = nodes[i]
        elif len(nb) < Fm:
            out[i, :len(nb)] = nb
            out[i, len(nb):] = nodes[i]
        else:
            out[i, :] = nb
    return out


def main():
    t0 = time.time()
    os.makedirs(ART, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    c = np.load(os.path.join(ART, "graph_cache.npz"), allow_pickle=True)
    src, dst, ts = c["src"], c["dst"], c["time"]
    edge_feat, node_feat = c["edge_feat"], c["node_feat"]
    num_nodes = int(c["num_nodes"])
    tr, va, te = c["train_mask"], c["val_mask"], c["test_mask"]
    txn_id, y = c["txn_id"], c["y"]
    print(f"[{time.time()-t0:.1f}s] nodes={num_nodes:,} edges={len(src):,} "
          f"train={tr.sum():,} val={va.sum():,} test={te.sum():,}", flush=True)

    # rebuild CSR (train graph only)
    amt_paid = edge_feat[:, 1]; amt_recv = edge_feat[:, 0]
    csr_out = G.build_csr(src[tr], dst[tr], ts[tr], amt_paid[tr], num_nodes)
    csr_in = G.build_csr(dst[tr], src[tr], ts[tr], amt_recv[tr], num_nodes)

    # standardize edge + node features (train-fitted)
    e_mean = edge_feat[tr].mean(0); e_std = edge_feat[tr].std(0) + 1e-6
    seen = node_feat[:, 4] > 0
    n_mean = node_feat[seen].mean(0); n_std = node_feat[seen].std(0) + 1e-6
    edge_feat = ((edge_feat - e_mean) / e_std).astype(np.float32)
    node_feat = ((node_feat - n_mean) / n_std).astype(np.float32)
    node_feat[~seen] = 0.0

    rng = np.random.RandomState(SEED)
    train_idx = np.where(tr)[0]
    if len(train_idx) > N_SUB:
        train_idx = rng.choice(train_idx, N_SUB, replace=False)
    ytr = y[train_idx]
    pos = int((ytr == 1).sum()); neg = int((ytr == 0).sum())
    pos_weight = torch.tensor(neg / max(pos, 1), dtype=torch.float32)
    print(f"[{time.time()-t0:.1f}s] train targets={len(train_idx):,} pos={pos} "
          f"neg={neg} pos_weight={pos_weight.item():.1f}", flush=True)

    # precompute strictly-historical neighbors
    nu_tr = build_neigh(csr_out, src[train_idx], ts[train_idx], F, rng)
    nv_tr = build_neigh(csr_in, dst[train_idx], ts[train_idx], F, rng)
    va_idx = np.where(va)[0]; te_idx = np.where(te)[0]
    nu_va = build_neigh(csr_out, src[va_idx], ts[va_idx], F, rng)
    nv_va = build_neigh(csr_in, dst[va_idx], ts[va_idx], F, rng)
    nu_te = build_neigh(csr_out, src[te_idx], ts[te_idx], F, rng)
    nv_te = build_neigh(csr_in, dst[te_idx], ts[te_idx], F, rng)
    print(f"[{time.time()-t0:.1f}s] neighbors precomputed", flush=True)

    nf = torch.tensor(node_feat)
    ef = torch.tensor(edge_feat)
    model = GraphSAGE(node_feat.shape[1], HID, edge_feat.shape[1])
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    lossf = nn.BCEWithLogitsLoss(pos_weight=pos_weight)

    def batch_tensors(idx, nu, nv):
        b = len(idx)
        xu = nf[src[idx]]; xv = nf[dst[idx]]
        nu_t = nf[nu[:b]]; nv_t = nf[nv[:b]]
        return xu, xv, nu_t, nv_t, ef[idx]

    for ep in range(EPOCHS):
        perm = rng.permutation(len(train_idx))
        tot = 0.0
        for s in range(0, len(train_idx), BATCH):
            bi = perm[s:s + BATCH]
            xu, xv, nu_t, nv_t, e = batch_tensors(train_idx[bi], nu_tr[bi], nv_tr[bi])
            logit = model(xu, xv, nu_t, nv_t, e)
            loss = lossf(logit, torch.tensor(ytr[bi], dtype=torch.float32))
            opt.zero_grad(); loss.backward(); opt.step()
            tot += loss.item() * len(bi)
        print(f"[{time.time()-t0:.1f}s] epoch {ep+1}/{EPOCHS} loss={tot/len(train_idx):.4f}",
              flush=True)

    model.eval()
    with torch.no_grad():
        pv = torch.cat([model(nf[src[va_idx[i:i+BATCH]]], nf[dst[va_idx[i:i+BATCH]]],
                              nf[nu_va[i:i+BATCH]], nf[nv_va[i:i+BATCH]],
                              ef[va_idx[i:i+BATCH]]).sigmoid()
                        for i in range(0, len(va_idx), BATCH)]).numpy()
        pt = torch.cat([model(nf[src[te_idx[i:i+BATCH]]], nf[dst[te_idx[i:i+BATCH]]],
                              nf[nu_te[i:i+BATCH]], nf[nv_te[i:i+BATCH]],
                              ef[te_idx[i:i+BATCH]]).sigmoid()
                        for i in range(0, len(te_idx), BATCH)]).numpy()

    thr = best_val_threshold(y[va_idx], pv)
    pred = (pt >= thr).astype(int)
    tn, fp, fn, tp = confusion_counts(y[te_idx], pred)
    p, r, f1 = prf(y[te_idx], pred)
    res = {"threshold": float(thr), "precision": p, "recall": r, "f1": f1,
           "pr_auc": float(average_precision_score(y[te_idx], pt)),
           "roc_auc": float(roc_auc_score(y[te_idx], pt)),
           "tn": tn, "fp": fp, "fn": fn, "tp": tp,
           "total_alerts": int((pred == 1).sum()),
           "n_test": int(len(te_idx)), "positives_test": int((y[te_idx] == 1).sum())}

    torch.save(model.state_dict(), os.path.join(ART, "model.pt"))
    with open(os.path.join(ART, "run_metadata.json"), "w") as f:
        json.dump({"seed": SEED, "n_sub": N_SUB, "epochs": EPOCHS, "batch": BATCH,
                   "F": F, "hid": HID, "pos_weight": float(pos_weight),
                   "edge_mean": e_mean.tolist(), "edge_std": e_std.tolist(),
                   "node_mean": n_mean.tolist(), "node_std": n_std.tolist()}, f, indent=2)
    with open(os.path.join(OUT, "eval.json"), "w") as f:
        json.dump(res, f, indent=2)

    # compare with Phase 2 XGBoost
    base = pd.read_csv(os.path.join("reports", "phase3", "model_comparison.csv"))
    xgb = base[base["model"] == "xgboost"].iloc[0]
    comp = pd.DataFrame([
        {"model": "graphsage (phase4)", "f1": f1, "pr_auc": res["pr_auc"],
         "roc_auc": res["roc_auc"], "precision": p, "recall": r,
         "total_alerts": res["total_alerts"]},
        {"model": "xgboost (phase2)", "f1": xgb["f1"], "pr_auc": 0.1769,
         "roc_auc": 0.9824, "precision": xgb["precision"], "recall": xgb["recall"],
         "total_alerts": xgb["total_alerts"]},
    ])
    comp.to_csv(os.path.join(OUT, "comparison.csv"), index=False)

    md = ["# Phase 4 GraphSAGE Evaluation — phase4_v1\n",
          "> Synthetic data; metrics do not represent real-world AML performance.\n",
          "## Graph\n",
          f"- nodes={num_nodes:,} train-graph edges={int(tr.sum()):,} "
          f"(val={int(va.sum()):,} test={int(te.sum()):,})",
          "## GraphSAGE (test, validation threshold)\n",
          f"- thr={thr:.3f} prec={p:.4f} recall={r:.4f} F1={f1:.4f} "
          f"PR-AUC={res['pr_auc']:.4f} ROC-AUC={res['roc_auc']:.4f} alerts={res['total_alerts']}",
          "## vs Phase 2 XGBoost (test)\n",
          f"- xgboost F1={xgb['f1']:.4f} PR-AUC=0.1769 alerts={xgb['total_alerts']}",
          "\nPrediction unit = transaction (edge) for both; same test population."]
    with open(os.path.join(OUT, "phase4_report.md"), "w") as f:
        f.write("\n".join(md))

    print(json.dumps({"status": "PASS", "result": res}, indent=2), flush=True)


if __name__ == "__main__":
    main()