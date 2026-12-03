"""Dashboard service: real PostgreSQL aggregates (no full-table loads)."""
from __future__ import annotations

from app.agents.db_readonly import query_all, query_one, readonly_connection


def get_dashboard(test: bool = False) -> dict:
    with readonly_connection(test=test) as c:
        total = query_one(c, "SELECT count(*) AS n FROM transactions")["n"]
        scored = query_one(c, "SELECT count(*) AS n FROM transaction_risk_scores")["n"]
        cats = query_all(c, "SELECT category, count(*) AS n FROM transaction_risk_scores "
                       "GROUP BY category ORDER BY n DESC")
        inv = query_all(c, "SELECT status, count(*) AS n FROM investigations GROUP BY status")
        recent = query_all(c, "SELECT investigation_id, txn_id, status, priority, created_at "
                          "FROM investigations ORDER BY created_at DESC LIMIT 10")
        high = query_all(c, "SELECT txn_id, hybrid_score, category FROM transaction_risk_scores "
                        "ORDER BY hybrid_score DESC LIMIT 10")
    by_status = {r["status"]: r["n"] for r in inv}
    return {
        "total_transactions": total,
        "scored_transactions": scored,
        "coverage_pct": round(100.0 * scored / total, 4) if total else 0.0,
        "category_distribution": [{"category": r["category"], "count": r["n"]} for r in cats],
        "investigations_total": sum(by_status.values()),
        "investigations_open": by_status.get("open", 0) + by_status.get("running", 0),
        "investigations_completed": by_status.get("completed", 0),
        "recent_investigations": [
            {"investigation_id": str(r["investigation_id"]), "txn_id": r["txn_id"],
             "status": r["status"], "priority": r["priority"], "created_at": r["created_at"]}
            for r in recent],
        "high_risk_sample": [
            {"txn_id": r["txn_id"], "hybrid_score": r["hybrid_score"], "category": r["category"]}
            for r in high],
        "note": (f"Stored Phase 6 risk scores cover {scored:,} of {total:,} transactions "
                 f"({(100.0*scored/total if total else 0):.2f}%); "
                 "transactions without a stored score are not scored."),
    }