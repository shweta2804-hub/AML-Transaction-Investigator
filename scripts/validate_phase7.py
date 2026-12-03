"""Phase 7 — post-ingestion validation report (queries the REAL database).

Produces reports/phase7/database_validation_report.md with actual query results:
source vs DB counts, inserted/skipped, duplicates, nulls/invalids, referential
integrity, risk-score consistency vs the Phase 6 artifact, and index definitions.
No success is claimed unless the queries verify it.
"""
from __future__ import annotations

import json
import os

import psycopg2
import pyarrow.parquet as pq

from db.config import get_settings

PROCESSED = os.path.join("data", "processed", "hi_small_v1")
MODELS = os.path.join("models", "phase6_v1")
OUT = os.path.join("reports", "phase7")


def _conn():
    s = get_settings()
    return psycopg2.connect(host=s.host, port=s.port, user=s.user,
                            password=s.password, dbname=s.db)


def scalar(cur, sql):
    cur.execute(sql)
    return cur.fetchone()[0]


def main():
    os.makedirs(OUT, exist_ok=True)
    src = {
        "accounts": pq.ParquetFile(os.path.join(PROCESSED, "accounts_clean.parquet")).metadata.num_rows,
        "transactions": pq.ParquetFile(os.path.join(PROCESSED, "transactions_clean.parquet")).metadata.num_rows,
        "labels": pq.ParquetFile(os.path.join(PROCESSED, "labels.parquet")).metadata.num_rows,
        "risk": pq.ParquetFile(os.path.join(MODELS, "transaction_scores.parquet")).metadata.num_rows,
    }
    ing = json.load(open(os.path.join(OUT, "ingestion_summary.json")))
    conn = _conn()
    rep = {"source": src, "ingestion": ing}
    try:
        with conn.cursor() as cur:
            db = {t: scalar(cur, f"SELECT count(*) FROM {t}") for t in
                  ("accounts", "transactions", "transaction_risk_scores", "labels",
                   "investigations", "investigation_events")}
            rep["db_counts"] = db
            rep["duplicates"] = {
                "transactions_is_duplicate_true": scalar(cur,
                    "SELECT count(*) FROM transactions WHERE is_duplicate"),
                "accounts_dup_bank_number": scalar(cur,
                    "SELECT count(*) FROM (SELECT bank_id,account_number FROM accounts "
                    "GROUP BY 1,2 HAVING count(*)>1) x"),
            }
            rep["nulls_invalids"] = {
                "txn_null_id": scalar(cur, "SELECT count(*) FROM transactions WHERE txn_id IS NULL"),
                "txn_null_ts": scalar(cur, "SELECT count(*) FROM transactions WHERE timestamp IS NULL"),
                "risk_null_score": scalar(cur,
                    "SELECT count(*) FROM transaction_risk_scores WHERE hybrid_score IS NULL"),
                "risk_category_out_of_set": scalar(cur,
                    "SELECT count(*) FROM transaction_risk_scores WHERE category NOT IN "
                    "('Low','Medium','High','Critical')"),
            }
            rep["referential_integrity"] = {
                "txn_from_orphan": scalar(cur,
                    "SELECT count(*) FROM transactions t LEFT JOIN accounts a "
                    "ON t.from_account_id=a.account_id WHERE a.account_id IS NULL"),
                "txn_to_orphan": scalar(cur,
                    "SELECT count(*) FROM transactions t LEFT JOIN accounts a "
                    "ON t.to_account_id=a.account_id WHERE a.account_id IS NULL"),
                "risk_orphan": scalar(cur,
                    "SELECT count(*) FROM transaction_risk_scores r LEFT JOIN transactions t "
                    "ON r.txn_id=t.txn_id WHERE t.txn_id IS NULL"),
                "labels_orphan": scalar(cur,
                    "SELECT count(*) FROM labels l LEFT JOIN transactions t "
                    "ON l.txn_id=t.txn_id WHERE t.txn_id IS NULL"),
            }
            # risk-score consistency vs Phase 6 artifact (full, keyed by txn_id)
            dbrisk = {}
            cur.execute("SELECT txn_id, hybrid_score, category FROM transaction_risk_scores")
            for tid, hs, cat in cur:
                dbrisk[tid] = (hs, cat)
            pf = pq.ParquetFile(os.path.join(MODELS, "transaction_scores.parquet"))
            mism = 0; checked = 0; missing = 0
            for b in pf.iter_batches(batch_size=50_000,
                                     columns=["txn_id", "hybrid_score", "category"]):
                d = b.to_pydict()
                for i in range(len(d["txn_id"])):
                    tid = d["txn_id"][i]
                    if tid not in dbrisk:
                        missing += 1; continue
                    hs, cat = dbrisk[tid]
                    checked += 1
                    if abs(float(hs) - float(d["hybrid_score"][i])) > 1e-3 or cat != d["category"][i]:
                        mism += 1
            rep["risk_consistency"] = {"checked": checked, "mismatches": mism,
                                       "missing_in_db": missing,
                                       "consistent": (mism == 0 and missing == 0)}
            cur.execute("SELECT indexname, indexdef FROM pg_indexes "
                        "WHERE schemaname='public' ORDER BY indexname")
            rep["indexes"] = [{"name": n, "def": d} for n, d in cur]
    finally:
        conn.close()

    ok = (rep["referential_integrity"]["txn_from_orphan"] == 0
          and rep["referential_integrity"]["txn_to_orphan"] == 0
          and rep["referential_integrity"]["risk_orphan"] == 0
          and rep["risk_consistency"]["consistent"]
          and db["transactions"] == src["transactions"]
          and db["accounts"] == src["accounts"]
          and db["transaction_risk_scores"] == src["risk"])
    rep["status"] = "PASS" if ok else "FAIL"
    json.dump(rep, open(os.path.join(OUT, "validation_full.json"), "w"), indent=2)

    md = ["# Phase 7 — Database Validation Report\n",
          f"**Status:** {rep['status']}\n", "## Source vs DB row counts\n",
          "| Table | Source (Parquet) | DB | Inserted | Skipped |",
          "|---|---|---|---|---|"]
    pairs = [("accounts", "accounts", "accounts_inserted", "accounts_skipped"),
             ("transactions", "transactions", "transactions_inserted", "transactions_skipped"),
             ("risk", "transaction_risk_scores", "risk_inserted", "risk_skipped"),
             ("labels", "labels", "labels_inserted", "labels_skipped")]
    for sk, dbt, ik, skp in pairs:
        md.append(f"| {dbt} | {src[sk]:,} | {db[dbt]:,} | {ing[ik]:,} | {ing[skp]:,} |")
    md.append("\n## Duplicates\n")
    for k, v in rep["duplicates"].items():
        md.append(f"- {k}: {v:,}")
    md.append("\n## Nulls / invalid\n")
    for k, v in rep["nulls_invalids"].items():
        md.append(f"- {k}: {v:,}")
    md.append("\n## Referential integrity (orphans, expect 0)\n")
    for k, v in rep["referential_integrity"].items():
        md.append(f"- {k}: {v:,}")
    rc = rep["risk_consistency"]
    md.append("\n## Risk-score consistency vs Phase 6 artifact\n")
    md.append(f"- checked={rc['checked']:,} mismatches={rc['mismatches']:,} "
              f"missing_in_db={rc['missing_in_db']:,} consistent={rc['consistent']}")
    md.append("\n## Indexes\n")
    for ix in rep["indexes"]:
        md.append(f"- `{ix['name']}`: `{ix['def']}`")
    md.append("\n> Source/DB counts are from actual Parquet metadata and SQL count(*) queries.")
    open(os.path.join(OUT, "database_validation_report.md"), "w", encoding="utf-8").write("\n".join(md))
    print(json.dumps({"status": rep["status"], "db_counts": db,
                      "referential_integrity": rep["referential_integrity"],
                      "risk_consistency": rc}, indent=2), flush=True)


if __name__ == "__main__":
    main()