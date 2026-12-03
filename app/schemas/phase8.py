"""Structured state, evidence, findings and report schemas (Pydantic v2).

Every finding carries an evidence reference and limitations; the report separates
observed facts, model signals and hypotheses. Decision support only — not proof.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Strength = Literal["high", "medium", "low"]
Termination = Literal["ok", "max_retries"]


class Evidence(BaseModel):
    evidence_id: str
    source: str                       # e.g. "transactions", "accounts", "transaction_risk_scores"
    ref_ids: list[str] = Field(default_factory=list)   # txn_id / account_id references
    observed_values: dict = Field(default_factory=dict)
    strength: Strength = "medium"


class Finding(BaseModel):
    finding_id: str
    description: str
    evidence_source: str
    ref_ids: list[str] = Field(default_factory=list)
    observed_values: dict = Field(default_factory=dict)
    reasoning: str = ""
    confidence: Strength = "medium"
    limitations: str = ""


class AccountFacts(BaseModel):
    account_id: str
    bank_id: int
    account_number: str
    bank_name: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None


class TransactionFacts(BaseModel):
    txn_id: str
    timestamp: datetime
    from_account_id: str
    to_account_id: str
    from_bank: int
    from_account: str
    to_bank: int
    to_account: str
    amount_received: float | None = None
    receiving_currency: str | None = None
    amount_paid: float | None = None
    payment_currency: str | None = None
    payment_format: str | None = None
    is_duplicate: bool = False
    dataset_version: str | None = None
    sender: AccountFacts | None = None
    receiver: AccountFacts | None = None
    unusual_traits: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class RiskFinding(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    has_score: bool
    txn_id: str
    category: str | None = None
    hybrid_score: float | None = None
    xgb: float | None = None
    graph: float | None = None
    anom_norm: float | None = None
    main_signal: str | None = None
    explanation: str | None = None
    model_version: str | None = None
    limitations: str = ""
    evidence: list[Evidence] = Field(default_factory=list)


class GraphFinding(BaseModel):
    txn_id: str
    from_account_id: str
    to_account_id: str
    from_out_degree: int = 0          # strictly-historical outgoing tx count
    from_in_degree: int = 0
    to_out_degree: int = 0
    to_in_degree: int = 0
    counterparties: list[str] = Field(default_factory=list)
    chain_indicators: list[str] = Field(default_factory=list)
    limitations: str = ""
    note: str = "DB-derived network metrics only; does NOT reproduce the trained GraphSAGE model."
    evidence: list[Evidence] = Field(default_factory=list)


class PatternFinding(Finding):
    pattern_type: str = "generic"


class VerificationResult(BaseModel):
    passed: bool
    rejected_finding_ids: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    notes: str = ""


class InvestigationReport(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    txn_id: str
    as_of: datetime
    generated_by: Literal["deterministic", "ollama"] = "deterministic"
    summary: str
    observed_facts: list[str] = Field(default_factory=list)
    model_signals: list[str] = Field(default_factory=list)
    network_findings: list[str] = Field(default_factory=list)
    detected_patterns: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    conclusion: str = ""
    evidence_refs: list[str] = Field(default_factory=list)


class InvestigationState(BaseModel):
    txn_id: str
    as_of: datetime
    transaction: TransactionFacts | None = None
    risk: RiskFinding | None = None
    graph: GraphFinding | None = None
    patterns: list[PatternFinding] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    verification: VerificationResult | None = None
    report: InvestigationReport | None = None
    errors: list[str] = Field(default_factory=list)
    rework: int = 0
    termination: Termination = "ok"
    investigation_id: str | None = None