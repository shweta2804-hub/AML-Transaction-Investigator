"""Phase 4 — Transaction graph construction, analytics, and strict-historical
neighbor sampling (memory-bounded, CPU-only).

Graph design:
- Node identity = composite (bank_id, account_number): (from_bank, from_account)
  for the sender, (to_bank, to_account) for the receiver.
- Directed edge = sender -> receiver (one per transaction).
- Prediction target / scoring unit = the TRANSACTION (edge), binary is_laundering.
  Same unit and population as Phase 2 (directly comparable).

Leakage safety (structural):
- Message-passing graph built ONLY from TRAIN-period edges (timestamp <=
  train_end from Phase 2 split metadata). Val/test edges never enter the graph.
- Neighbor sampling for a target at time T uses only edges with time STRICTLY < T,
  so the target edge and all same-timestamp edges are auto-excluded.
- Labels are never graph/edge features.

Cache: models/phase4_v1/graph_cache.npz + graph_statistics.json.
"""
from __future__ import annotations

import json
import os
from typing import Iterable

import numpy as np
import pandas as pd

BASE = os.path.join("data", "processed", "hi_small_v1")
ART = os.path.join("models", "phase4_v1")
PHASE2_META = os.path.join("models", "phase2_v1", "split_metadata.json")
PHASE2_FEATS = os.path.join("models", "phase2_v1", "features.parquet")

EDGE_FEATURE_COLS = [
    "amount_received", "amount_paid", "log_amount_received", "log_amount_paid",
    "amount_ratio", "currency_match", "hour", "day", "dayofweek",
    "sender_prior_count", "receiver_prior_count",
    "prior_out_degree", "prior_in_degree",
]
FORBIDDEN_EDGE_FEATURES = {"is_laundering", "is_duplicate", "txn_id",
                           "from_account", "to_account", "from_bank", "to_bank"}


# ---- pure helpers (unit-tested) -------------------------------------------
def make_node_keys(from_bank, from_account, to_bank, to_account):
    from_str = np.char.add(np.char.add(from_bank.astype(str), "|"),
                           from_account.astype(str))
    to_str = np.char.add(np.char.add(to_bank.astype(str), "|"),
                         to_account.astype(str))
    return from_str, to_str


def factorize_nodes(from_str, to_str):
    codes, uniques = pd.factorize(np.concatenate([from_str, to_str]))
    n = len(from_str)
    return codes[:n].astype(np.int32), codes[n:].astype(np.int32), len(uniques)


def build_csr(src, dst, time, weight, num_nodes):
    order = np.lexsort((time, src))
    s = src[order]; d = dst[order]; t = time[order]; w = weight[order]
    counts = np.bincount(s, minlength=num_nodes)
    indptr = np.concatenate([[0], np.cumsum(counts)]).astype(np.int64)
    return {"indptr": indptr, "indices": d.astype(np.int32),
            "times": t.astype(np.int64), "weights": w.astype(np.float32)}


def prior_count(csr, node, T):
    """#edges from `node` with time STRICTLY < T (target edge auto-excluded)."""
    a, b = csr["indptr"][node], csr["indptr"][node + 1]
    return int(np.searchsorted(csr["times"][a:b], T, side="left"))


def sample_neighbors(csr, node, T, F, rng):
    """Sample up to F neighbor node ids with time STRICTLY < T."""
    a, b = csr["indptr"][node], csr["indptr"][node + 1]
    k = int(np.searchsorted(csr["times"][a:b], T, side="left"))
    if k <= 0:
        return np.array([], dtype=np.int32)
    idx = np.arange(k) if k <= F else rng.choice(k, size=F, replace=False)
    return csr["indices"][a + idx]


def _reduce_by_indptr(weights, indptr, num_nodes):
    out = np.zeros(num_nodes, dtype=np.float32)
    for n in range(num_nodes):
        a, b = indptr[n], indptr[n + 1]
        if b > a:
            out[n] = weights[a:b].sum()
    return out


def node_features_from_csr(csr_out, csr_in, num_nodes):
    out_deg = np.diff(csr_out["indptr"]).astype(np.float32)
    in_deg = np.diff(csr_in["indptr"]).astype(np.float32)
    tot_sent = _reduce_by_indptr(csr_out["weights"], csr_out["indptr"], num_nodes)
    tot_recv = _reduce_by_indptr(csr_in["weights"], csr_in["indptr"], num_nodes)
    seen = ((out_deg + in_deg) > 0).astype(np.float32)
    return np.column_stack([np.log1p(out_deg), np.log1p(in_deg),
                            np.log1p(tot_sent), np.log1p(tot_recv),
                            seen]).astype(np.float32)


def vectorized_prior_counts(src, dst, time, train_mask):
    """Strictly-historical prior degree for every edge (vectorized).

    For a target at time T: prior_out = #train edges with same src and time < T;
    prior_in  = #train edges with same dst and time < T. Because train edges
    (time <= train_end) precede val/test edges within each group, a train target
    uses cum-before and a val/test target uses the group train total.
    """
    df = pd.DataFrame({"src": src, "dst": dst, "time": time, "train": train_mask})
    # prior_out
    d1 = df.sort_values(["src", "time"], kind="stable")
    g = d1.groupby("src")["train"]
    cum = g.cumsum(); tot = g.transform("sum")
    d1["po"] = np.where(d1["train"].to_numpy(), cum.to_numpy() - d1["train"].to_numpy(),
                        tot.to_numpy())
    prior_out = d1["po"].reindex(df.index).to_numpy().astype(np.float32)
    # prior_in
    d2 = df.sort_values(["dst", "time"], kind="stable")
    g2 = d2.groupby("dst")["train"]
    cum2 = g2.cumsum(); tot2 = g2.transform("sum")
    d2["pi"] = np.where(d2["train"].to_numpy(), cum2.to_numpy() - d2["train"].to_numpy(),
                        tot2.to_numpy())
    prior_in = d2["pi"].reindex(df.index).to_numpy().astype(np.float32)
    return prior_out, prior_in


def assert_edge_features_safe(cols: Iterable[str]) -> None:
    bad = set(cols) & FORBIDDEN_EDGE_FEATURES
    if bad:
        raise ValueError(f"forbidden edge features: {bad}")


# ---- build + cache --------------------------------------------------------
def build_all():
    os.makedirs(ART, exist_ok=True)
    tx = pd.read_parquet(os.path.join(BASE, "transactions_clean.parquet"),
                         columns=["txn_id", "timestamp", "from_bank", "from_account",
                                  "to_bank", "to_account", "amount_paid",
                                  "amount_received"])
    feats = pd.read_parquet(PHASE2_FEATS)
    labels = pd.read_parquet(os.path.join(BASE, "labels.parquet"))
    y = pd.Series(labels["is_laundering"].to_numpy(),
                  index=labels["txn_id"]).loc[tx["txn_id"]].to_numpy().astype(int)

    with open(PHASE2_META) as f:
        meta = json.load(f)
    train_end = pd.Timestamp(meta["train_end"]); val_end = pd.Timestamp(meta["val_end"])
    buffer = pd.Timedelta(meta["buffer"])
    ts = pd.to_datetime(tx["timestamp"]).to_numpy()

    from_str, to_str = make_node_keys(tx["from_bank"].to_numpy(),
                                      tx["from_account"].to_numpy(),
                                      tx["to_bank"].to_numpy(),
                                      tx["to_account"].to_numpy())
    src, dst, num_nodes = factorize_nodes(from_str, to_str)

    train_mask = ts <= np.datetime64(train_end)
    val_mask = (ts > np.datetime64(train_end + buffer)) & (ts <= np.datetime64(val_end))
    test_mask = ts > np.datetime64(val_end + buffer)

    amt_paid = tx["amount_paid"].to_numpy().astype(np.float32)
    amt_recv = tx["amount_received"].to_numpy().astype(np.float32)
    csr_out = build_csr(src[train_mask], dst[train_mask], ts[train_mask],
                        amt_paid[train_mask], num_nodes)
    csr_in = build_csr(dst[train_mask], src[train_mask], ts[train_mask],
                       amt_recv[train_mask], num_nodes)
    node_feat = node_features_from_csr(csr_out, csr_in, num_nodes)

    base = feats[["amount_received", "amount_paid", "log_amount_received",
                  "log_amount_paid", "amount_ratio", "currency_match",
                  "hour", "day", "dayofweek", "sender_prior_count",
                  "receiver_prior_count"]].to_numpy().astype(np.float32)
    base = np.nan_to_num(base, nan=0.0)
    prior_out, prior_in = vectorized_prior_counts(src, dst, ts, train_mask)
    edge_feat = np.column_stack([base, prior_out, prior_in]).astype(np.float32)
    assert_edge_features_safe(EDGE_FEATURE_COLS)

    np.savez(os.path.join(ART, "graph_cache.npz"),
             src=src, dst=dst, time=ts, edge_feat=edge_feat, node_feat=node_feat,
             num_nodes=num_nodes, train_mask=train_mask, val_mask=val_mask,
             test_mask=test_mask, txn_id=tx["txn_id"].to_numpy().astype(str),
             y=y, train_end=str(train_end), val_end=str(val_end), buffer=str(buffer))

    stats = {
        "num_nodes": int(num_nodes),
        "num_edges_total": int(len(tx)),
        "num_edges_train_graph": int(train_mask.sum()),
        "split_counts": {"train": int(train_mask.sum()), "val": int(val_mask.sum()),
                         "test": int(test_mask.sum())},
        "split_positives": {"train": int(y[train_mask].sum()), "val": int(y[val_mask].sum()),
                            "test": int(y[test_mask].sum())},
        "avg_out_degree": float(np.diff(csr_out["indptr"]).mean()),
        "max_out_degree": int(np.diff(csr_out["indptr"]).max()),
        "avg_in_degree": float(np.diff(csr_in["indptr"]).mean()),
        "max_in_degree": int(np.diff(csr_in["indptr"]).max()),
        "train_end": str(train_end), "val_end": str(val_end), "buffer": str(buffer),
        "edge_feature_cols": EDGE_FEATURE_COLS,
    }
    with open(os.path.join(ART, "graph_statistics.json"), "w") as f:
        json.dump(stats, f, indent=2)
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    build_all()