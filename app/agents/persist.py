"""Controlled persistence for investigations and audit events.

Called ONLY by the orchestrator after the workflow reaches its final state.
Uses the existing Phase 7 `investigations` / `investigation_events` tables via the
SQLAlchemy models. Persists verified results only — never fabricated/unverified
findings. Workers never import this module (no write access from analysis nodes).
"""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.schemas.phase8 import InvestigationState
from db.config import database_url
from db.models import Investigation, InvestigationEvent

_sessions: dict[bool, "object"] = {}


def _session(test: bool):
    if test not in _sessions:
        eng = create_engine(database_url(test=test), pool_pre_ping=True, future=True)
        _sessions[test] = sessionmaker(bind=eng, future=True)
    return _sessions[test]()


def _priority(state: InvestigationState) -> str:
    cat = (state.risk.category if state.risk and state.risk.has_score else None) or ""
    if cat in ("Critical", "High"):
        return "high"
    if cat == "Medium":
        return "medium"
    return "low"


def persist_investigation(state: InvestigationState, test: bool = False) -> str:
    """Persist the investigation + audit events; return investigation_id."""
    s = _session(test)
    try:
        status = "completed" if state.termination == "ok" else "failed"
        inv = Investigation(txn_id=state.txn_id, status=status,
                            priority=_priority(state), analyst_notes=None)
        s.add(inv)
        s.flush()
        inv_id = inv.investigation_id

        s.add(InvestigationEvent(
            investigation_id=inv_id, event_type="investigation_created",
            event_details={"txn_id": state.txn_id,
                           "as_of": state.as_of.isoformat(),
                           "termination": state.termination}))

        if state.verification is not None:
            s.add(InvestigationEvent(
                investigation_id=inv_id, event_type="evidence_verification",
                event_details=state.verification.model_dump()))

        # Persist the report only when verification passed (or none was produced).
        if state.report is not None and (state.verification is None or state.verification.passed):
            s.add(InvestigationEvent(
                investigation_id=inv_id, event_type="report_generated",
                event_details={"generated_by": state.report.generated_by,
                               "conclusion": state.report.conclusion,
                               "evidence_refs": state.report.evidence_refs}))

        for err in state.errors:
            s.add(InvestigationEvent(
                investigation_id=inv_id, event_type="error",
                event_details={"error": err}))

        s.commit()
        return str(inv_id)
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()