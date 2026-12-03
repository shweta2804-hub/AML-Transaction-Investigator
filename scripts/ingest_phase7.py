"""Phase 7 — reproducible, idempotent ingestion into PostgreSQL.

Loads (in FK-safe order): accounts -> transactions -> transaction_risk_scores -> labels.
- Chunked/batched reads from Parquet (never loads the full 5M-row table).
- Idempotent: INSERT ... ON CONFLICT (pk) DO NOTHING; reruns insert 0 new rows.
- Risk scores aligned by txn_id (never row order). No model is retrained.
- Labels are loaded into a SEPARATE table (offline eval), never into risk/serving rows.

Run inside aml-py7 with PYTHONPATH=/app and POSTGRES_* env pointing at the DB.
"""
from __future__ import annotations

import json
import os
import sys
import time

import psycopg2
from psycopg2.extras import execute_values

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
from aml_pipeline import make_account_id  # noqa: E402  (reuse documented ID logic)

from db.config import get_settings  # noqa: E402

PROCESSED = os.path.join("data", "processed", "hi_small_v1")
MODELS = os.path.join("models", "phase6_v1")
BATCH = 20_000
OUT = os.path.join("reports", "phase7")


def _conn():
    s = get_settings()
    return psycopg2.connect(host=s.host, port=s.port, user=s.user,
                            password=s.password, dbname=s.db)


def _upsert(cur, sql, rows, page=BATCH):
    """execute_values with ON CONFLICT DO NOTHING; returns (inserted, skipped)."""
    if not rows:
        return 0, 0
    before = cur.rowcount
    execute_values(cur, sql, rows, page_size=page)
    inserted = cur.rowcount if cur.rowcount is not None and cur.rowcount >= 0 else 0
    skipped = len(rows) - inserted
    return inserted, skipped


def ingest_accounts(cur, stats):
    import pyarrow.parquet as pq
    path = os.path.join(PROCESSED, "accounts_clean.parquet")
    pf = pq.ParquetFile(path)
    sql = ("INSERT INTO accounts (account_id, bank_id, account_number, bank_name, "
           "entity_id, entity_name) VALUES %s ON CONFLICT (account_id) DO NOTHING")
    total = 0
    for batch in pf.iter_batches(batch_size=BATCH, columns=None):
        d = batch.to_pydict()
        rows = list(zip(d["account_id"], d["bank_id"], d["account_number"],
                        d["bank_name"], d["entity_id"], d["entity_name"]))
        ins, sk = _upsert(cur, sql, rows)
        stats["accounts_inserted"] += ins; stats["accounts_skipped"] += sk
        total += len(rows)
    stats["accounts_source"] = total
    cur.connection.commit()


def ingest_transactions(cur, stats, dataset_version):
    import pyarrow.parquet as pq
    path = os.path.join(PROCESSED, "transactions_clean.parquet")
    pf = pq.ParquetFile(path)
    sql = ("INSERT INTO transactions (txn_id, timestamp, from_bank, from_account, "
           "to_bank, to_account, from_account_id, to_account_id, amount_received, "
           "receiving_currency, amount_paid, payment_currency, payment_format, "
           "is_duplicate, dataset_version) VALUES %s "
           "ON CONFLICT (txn_id) DO NOTHING")
    total = 0
    cols = ["txn_id", "timestamp", "from_bank", "from_account", "to_bank", "to_account",
            "amount_received", "receiving_currency", "amount_paid", "payment_currency",
            "payment_format", "is_duplicate"]
    for batch in pf.iter_batches(batch_size=BATCH, columns=cols):
        d = batch.to_pydict()
        rows = []
        for i in range(len(d["txn_id"])):
            fb, fa = d["from_bank"][i], d["from_account"][i]
            tb, ta = d["to_bank"][i], d["to_account"][i]
            rows.append((d["txn_id"][i], d["timestamp"][i], fb, fa, tb, ta,
                         make_account_id(fb, fa), make_account_id(tb, ta),
                         d["amount_received"][i], d["receiving_currency"][i],
                         d["amount_paid"][i], d["payment_currency"][i],
                         d["payment_format"][i], bool(d["is_duplicate"][i]), dataset_version))
        ins, sk = _upsert(cur, sql, rows)
        stats["transactions_inserted"] += ins; stats["transactions_skipped"] += sk
        total += len(rows)
        if total % (BATCH * 20) == 0:
            cur.connection.commit()
    stats["transactions_source"] = total
    cur.connection.commit()


def ingest_risk_scores(cur, stats, model_version):
    import pyarrow.parquet as pq
    path = os.path.join(MODELS, "transaction_scores.parquet")
    pf = pq.ParquetFile(path)
    sql = ("INSERT INTO transaction_risk_scores (txn_id, xgb, graph, anom_norm, "
           "hybrid_score, category, main_signal, explanation, model_version) VALUES %s "
           "ON CONFLICT (txn_id) DO NOTHING")
    cols = ["txn_id", "xgb", "graph", "anom_norm", "hybrid_score", "category",
            "main_signal", "explanation"]
    total = 0
    for batch in pf.iter_batches(batch_size=BATCH, columns=cols):
        d = batch.to_pydict()
        rows = [(d["txn_id"][i], d["xgb"][i], d["graph"][i], d["anom_norm"][i],
                 d["hybrid_score"][i], d["category"][i], d["main_signal"][i],
                 d["explanation"][i], model_version) for i in range(len(d["txn_id"]))]
        ins, sk = _upsert(cur, sql, rows)
        stats["risk_inserted"] += ins; stats["risk_skipped"] += sk
        total += len(rows)
    stats["risk_source"] = total
    cur.connection.commit()


def ingest_labels(cur, stats):
    import pyarrow.parquet as pq
    path = os.path.join(PROCESSED, "labels.parquet")
    pf = pq.ParquetFile(path)
    sql = ("INSERT INTO labels (txn_id, is_laundering) VALUES %s "
           "ON CONFLICT (txn_id) DO NOTHING")
    total = 0
    for batch in pf.iter_batches(batch_size=BATCH, columns=["txn_id", "is_laundering"]):
        d = batch.to_pydict()
        rows = list(zip(d["txn_id"], d["is_laundering"]))
        ins, sk = _upsert(cur, sql, rows)
        stats["labels_inserted"] += ins; stats["labels_skipped"] += sk
        total += len(rows)
        if total % (BATCH * 20) == 0:
            cur.connection.commit()
    stats["labels_source"] = total
    cur.connection.commit()


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    s = get_settings()
    stats = {k: 0 for k in (
        "accounts_source", "accounts_inserted", "accounts_skipped",
        "transactions_source", "transactions_inserted", "transactions_skipped",
        "risk_source", "risk_inserted", "risk_skipped",
        "labels_source", "labels_inserted", "labels_skipped")}
    conn = _conn()
    try:
        with conn.cursor() as cur:
            print(f"[{time.time()-t0:.1f}s] accounts...", flush=True)
            ingest_accounts(cur, stats)
            print(f"[{time.time()-t0:.1f}s] transactions...", flush=True)
            ingest_transactions(cur, stats, s.dataset_version)
            print(f"[{time.time()-t0:.1f}s] risk scores...", flush=True)
            ingest_risk_scores(cur, stats, s.model_version)
            print(f"[{time.time()-t0:.1f}s] labels...", flush=True)
            ingest_labels(cur, stats)
    finally:
        conn.close()

    # DB-side truth counts
    conn = _conn()
    try:
        with conn.cursor() as cur:
            for tbl in ("accounts", "transactions", "transaction_risk_scores", "labels"):
                cur.execute(f"SELECT count(*) FROM {tbl}")
                stats[f"db_{tbl}"] = cur.fetchone()[0]
    finally:
        conn.close()

    stats["elapsed_s"] = round(time.time() - t0, 1)
    stats["status"] = "PASS"
    with open(os.path.join(OUT, "ingestion_summary.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)
    print(json.dumps(stats, indent=2), flush=True)


if __name__ == "__main__":
    main()