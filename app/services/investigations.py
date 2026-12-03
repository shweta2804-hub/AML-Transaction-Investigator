"""Investigation service: wraps the Phase 8 orchestrator; controlled persistence.

- create_investigation: validates txn, locks the txn row (serializes concurrent
  duplicates), returns an existing active investigation or creates a 'running' one.
- run_investigation_task: background execution of the EXISTING Phase 8 workflow
  (persist=False), then updates the row status and appends audit events.
No investigation logic is reimplemented here.
"""
from __future__ import annotations

import uuid

from sqlalchemy import select, update

from app.agents.db_readonly import query_all, query_one, readonly_connection
from app.agents.orchestrator import run_investigation
from db.connection import get_session
from db.models import Investigation, InvestigationEvent, Transaction

ACTIVE = ("open", "running", "pending")


def _exists_txn(test: bool, txn_id: str) -> bool:
    with readonly_connection(test=test) as c:
        return query_one(c, "SELECT 1 AS x FROM transactions WHERE txn_id=:t", t=txn_id) is not None


def create_investigation(txn_id: str, user_email: str, test: bool = False) -> dict:
    s = get_session()
    try:
        # lock the transaction row so concurrent POSTs for the same txn serialize
        txn = s.execute(select(Transaction).where(Transaction.txn_id == txn_id)
                        .with_for_update()).scalar_one_or_none()
        if txn is None:
            return {"error": "not_found"}
        active = s.execute(select(Investigation)
                           .where(Investigation.txn_id == txn_id,
                                  Investigation.status.in_(ACTIVE))
                           .order_by(Investigation.created_at.desc())).scalars().first()
        if active is not None:
            return {"investigation_id": str(active.investigation_id),
                    "status": active.status, "existing": True}
        inv = Investigation(txn_id=txn_id, status="running", priority="medium")
        s.add(inv)
        s.flush()
        s.add(InvestigationEvent(
            investigation_id=inv.investigation_id, event_type="investigation_created",
            event_details={"txn_id": txn_id, "initiated_by": user_email}))
        s.commit()
        return {"investigation_id": str(inv.investigation_id), "status": "running",
                "existing": False}
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def run_investigation_task(investigation_id: str, txn_id: str, user_email: str,
                           test: bool = False) -> None:
    """Background: run Phase 8 workflow, then persist accurate status + events."""
    try:
        final = run_investigation(txn_id, test=test, persist=False)
    except Exception as e:  # unrecoverable
        _finish(investigation_id, status="failed",
                events=[("error", {"error": str(e)})], test=test)
        return
    events = []
    if final.verification is not None:
        events.append(("evidence_verification", final.verification.model_dump(mode="json")))
    if final.report is not None and (final.verification is None or final.verification.passed):
        events.append(("report_generated", final.report.model_dump(mode="json")))
    for err in final.errors:
        events.append(("error", {"error": err}))
    status = "completed" if final.termination == "ok" else "failed"
    _finish(investigation_id, status=status, events=events, test=test)


def _finish(investigation_id: str, status: str, events, test: bool) -> None:
    s = get_session()
    try:
        inv = s.get(Investigation, uuid.UUID(investigation_id))
        if inv is None:
            return
        inv.status = status
        for etype, details in events:
            s.add(InvestigationEvent(investigation_id=inv.investigation_id,
                                     event_type=etype, event_details=details))
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def list_investigations(limit: int = 50, offset: int = 0, test: bool = False) -> dict:
    limit = max(1, min(limit, 200)); offset = max(0, offset)
    with readonly_connection(test=test) as c:
        total = query_one(c, "SELECT count(*) AS n FROM investigations")["n"]
        rows = query_all(c, "SELECT investigation_id, txn_id, status, priority, created_at, "
                         "updated_at FROM investigations ORDER BY created_at DESC "
                         "LIMIT :lim OFFSET :off", lim=limit, off=offset)
    items = [{"investigation_id": str(r["investigation_id"]), "txn_id": r["txn_id"],
              "status": r["status"], "priority": r["priority"],
              "created_at": r["created_at"], "updated_at": r["updated_at"]} for r in rows]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def get_investigation(investigation_id: str, test: bool = False) -> dict | None:
    with readonly_connection(test=test) as c:
        r = query_one(c, "SELECT investigation_id, txn_id, status, priority, created_at, "
                      "updated_at FROM investigations WHERE investigation_id=:i",
                      i=uuid.UUID(investigation_id))
    if r is None:
        return None
    return {"investigation_id": str(r["investigation_id"]), "txn_id": r["txn_id"],
            "status": r["status"], "priority": r["priority"],
            "created_at": r["created_at"], "updated_at": r["updated_at"]}


def get_events(investigation_id: str, test: bool = False) -> list[dict]:
    with readonly_connection(test=test) as c:
        rows = query_all(c, "SELECT event_id, investigation_id, event_type, event_details, "
                         "created_at FROM investigation_events WHERE investigation_id=:i "
                         "ORDER BY created_at ASC", i=uuid.UUID(investigation_id))
    return [{"event_id": str(r["event_id"]), "investigation_id": str(r["investigation_id"]),
             "event_type": r["event_type"], "event_details": r["event_details"],
             "created_at": r["created_at"]} for r in rows]


def update_notes(investigation_id: str, notes: str, test: bool = False) -> bool:
    s = get_session()
    try:
        inv = s.get(Investigation, uuid.UUID(investigation_id))
        if inv is None:
            return False
        inv.analyst_notes = notes
        s.add(InvestigationEvent(investigation_id=inv.investigation_id,
                                 event_type="note_added",
                                 event_details={"note": notes}))
        s.commit()
        return True
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def get_report(investigation_id: str, test: bool = False) -> dict | None:
    inv = get_investigation(investigation_id, test=test)
    if inv is None:
        return None
    report = None
    for e in get_events(investigation_id, test=test):
        if e["event_type"] == "report_generated":
            report = e["event_details"]
    return {**inv, "report": report}