"""Transaction & risk service: indexed, parameterized, read-only, paginated."""
from __future__ import annotations

from app.agents.db_readonly import query_all, query_one, readonly_connection

_TXN_COLS = ("txn_id", "timestamp", "from_bank", "from_account", "to_bank", "to_account",
             "from_account_id", "to_account_id", "amount_received", "receiving_currency",
             "amount_paid", "payment_currency", "payment_format", "is_duplicate",
             "dataset_version")
_ACCT_COLS = ("account_id", "bank_id", "account_number", "bank_name", "entity_id", "entity_name")


def _risk(c, txn_id):
    r = query_one(c, "SELECT hybrid_score, category, xgb, graph, anom_norm, main_signal, "
                  "model_version, explanation FROM transaction_risk_scores WHERE txn_id=:t", t=txn_id)
    if r is None:
        return {"available": False, "txn_id": txn_id}
    return {"available": True, "txn_id": txn_id, **dict(r)}


def get_transaction(txn_id: str, test: bool = False) -> dict | None:
    with readonly_connection(test=test) as c:
        row = query_one(c, "SELECT * FROM transactions WHERE txn_id=:t", t=txn_id)
        if row is None:
            return None
        d = dict(row)
        sender = query_one(c, "SELECT * FROM accounts WHERE account_id=:a", a=d["from_account_id"])
        receiver = query_one(c, "SELECT * FROM accounts WHERE account_id=:a", a=d["to_account_id"])
        risk = _risk(c, txn_id)
    return {"txn_id": d["txn_id"], "timestamp": d["timestamp"], "from_bank": d["from_bank"],
            "from_account": d["from_account"], "to_bank": d["to_bank"], "to_account": d["to_account"],
            "from_account_id": d["from_account_id"], "to_account_id": d["to_account_id"],
            "amount_received": d["amount_received"], "receiving_currency": d["receiving_currency"],
            "amount_paid": d["amount_paid"], "payment_currency": d["payment_currency"],
            "payment_format": d["payment_format"], "is_duplicate": d["is_duplicate"],
            "dataset_version": d["dataset_version"],
            "sender": dict(sender) if sender else None,
            "receiver": dict(receiver) if receiver else None,
            "has_risk_score": risk["available"],
            "risk": risk if risk["available"] else None}


def get_risk(txn_id: str, test: bool = False) -> dict:
    with readonly_connection(test=test) as c:
        return _risk(c, txn_id)


def search_transactions(amount_min=None, amount_max=None, currency=None, from_ts=None,
                        to_ts=None, from_account=None, to_account=None,
                        limit: int = 50, offset: int = 0, test: bool = False) -> dict:
    where, params = [], {}
    if amount_min is not None:
        where.append("amount_paid >= :amin"); params["amin"] = amount_min
    if amount_max is not None:
        where.append("amount_paid <= :amax"); params["amax"] = amount_max
    if currency:
        where.append("payment_currency = :cur"); params["cur"] = currency
    if from_ts is not None:
        where.append("timestamp >= :fts"); params["fts"] = from_ts
    if to_ts is not None:
        where.append("timestamp <= :tts"); params["tts"] = to_ts
    if from_account:
        where.append("from_account_id = :fa"); params["fa"] = from_account
    if to_account:
        where.append("to_account_id = :ta"); params["ta"] = to_account
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    limit = max(1, min(limit, 200)); offset = max(0, offset)
    with readonly_connection(test=test) as c:
        total = query_one(c, f"SELECT count(*) AS n FROM transactions{clause}", **params)["n"]
        rows = query_all(c, "SELECT t.txn_id, t.timestamp, t.from_account_id, t.to_account_id, "
                         "t.amount_paid, t.payment_currency, t.payment_format, "
                         "r.category AS category, (r.txn_id IS NOT NULL) AS has_risk "
                         f"FROM transactions t LEFT JOIN transaction_risk_scores r "
                         f"ON r.txn_id=t.txn_id{clause} "
                         f"ORDER BY t.timestamp DESC LIMIT :lim OFFSET :off",
                         **params, lim=limit, off=offset)
    items = [{"txn_id": r["txn_id"], "timestamp": r["timestamp"],
              "from_account_id": r["from_account_id"], "to_account_id": r["to_account_id"],
              "amount_paid": r["amount_paid"], "payment_currency": r["payment_currency"],
              "payment_format": r["payment_format"], "has_risk_score": r["has_risk"],
              "category": r["category"]} for r in rows]
    return {"items": items, "total": total, "limit": limit, "offset": offset}