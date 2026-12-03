"""LangGraph orchestration (Task 5).

Builds a StateGraph over InvestigationState. Workers are deterministic and bound
to a single READ-ONLY connection. One bounded verification->rework loop; invalid
input or unrecoverable errors terminate the workflow. Persistence happens only in
run_investigation() after the graph reaches END.
"""
from __future__ import annotations

from datetime import datetime, timezone

from langgraph.graph import END, START, StateGraph

from app.agents import workers
from app.agents.db_readonly import readonly_connection
from app.agents.llm import LLMClient, build_client
from app.agents.persist import persist_investigation
from app.schemas.phase8 import InvestigationState


def _build_graph(conn, client: LLMClient):
    def transaction_node(state: InvestigationState):
        try:
            t = workers.transaction_analysis(conn, state.txn_id, state.as_of)
            return {"transaction": t,
                    "evidence": list(state.evidence) + t.evidence}
        except ValueError as e:
            return {"errors": [str(e)], "termination": "max_retries"}

    def risk_node(state: InvestigationState):
        r = workers.risk_assessment(conn, state.txn_id)
        return {"risk": r, "evidence": list(state.evidence) + r.evidence}

    def graph_node(state: InvestigationState):
        g = workers.graph_investigation(conn, state.txn_id, state.transaction)
        return {"graph": g, "evidence": list(state.evidence) + g.evidence}

    def pattern_node(state: InvestigationState):
        pats = workers.pattern_analysis(conn, state.txn_id, state.transaction)
        return {"patterns": pats}

    def verification_node(state: InvestigationState):
        vr = workers.evidence_verification(state)
        if not vr.passed and state.rework < 1:
            return {"verification": vr, "rework": state.rework + 1}
        return {"verification": vr}

    def report_node(state: InvestigationState):
        rep = workers.build_report(state, client)
        return {"report": rep}

    g = StateGraph(InvestigationState)
    g.add_node("transaction_analysis", transaction_node)
    g.add_node("risk_assessment", risk_node)
    g.add_node("graph_investigation", graph_node)
    g.add_node("pattern_analysis", pattern_node)
    g.add_node("evidence_verification", verification_node)
    g.add_node("report_generation", report_node)

    g.add_edge(START, "transaction_analysis")
    g.add_conditional_edges("transaction_analysis",
                            lambda s: "end" if s.termination != "ok" else "risk_assessment",
                            {"risk_assessment": "risk_assessment", "end": END})
    g.add_edge("risk_assessment", "graph_investigation")
    g.add_edge("graph_investigation", "pattern_analysis")
    g.add_edge("pattern_analysis", "evidence_verification")
    g.add_conditional_edges("evidence_verification",
                            lambda s: "report_generation" if (s.verification and s.verification.passed)
                            or s.rework >= 1 else "pattern_analysis",
                            {"report_generation": "report_generation", "pattern_analysis": "pattern_analysis"})
    g.add_edge("report_generation", END)
    return g.compile()


def run_investigation(txn_id: str, as_of: datetime | None = None,
                      test: bool = False, client: LLMClient | None = None,
                      persist: bool = True) -> InvestigationState:
    if client is None:
        client = build_client()
    if as_of is None:
        as_of = datetime.now(timezone.utc)
    init = InvestigationState(txn_id=txn_id, as_of=as_of)
    with readonly_connection(test=test) as conn:
        graph = _build_graph(conn, client)
        raw = graph.invoke(init)
        final = InvestigationState.model_validate(raw)
    if persist and final.termination == "ok":
        final.investigation_id = persist_investigation(final, test=test)  # type: ignore[attr-defined]
    return final