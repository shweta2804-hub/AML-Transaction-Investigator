"""API request/response schemas (Pydantic v2)."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str


class UserOut(BaseModel):
    user_id: str
    email: str
    role: str
    is_active: bool
    created_at: datetime | None = None


class CategoryCount(BaseModel):
    category: str | None
    count: int


class RecentInvestigation(BaseModel):
    investigation_id: str
    txn_id: str
    status: str
    priority: str
    created_at: datetime | None


class HighRiskItem(BaseModel):
    txn_id: str
    hybrid_score: float | None
    category: str | None


class DashboardResponse(BaseModel):
    total_transactions: int
    scored_transactions: int
    coverage_pct: float
    category_distribution: list[CategoryCount]
    investigations_total: int
    investigations_open: int
    investigations_completed: int
    recent_investigations: list[RecentInvestigation]
    high_risk_sample: list[HighRiskItem]
    note: str


class AccountOut(BaseModel):
    account_id: str
    bank_id: int
    account_number: str
    bank_name: str | None = None
    entity_id: str | None = None
    entity_name: str | None = None


class RiskScoreOut(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    available: bool
    txn_id: str
    hybrid_score: float | None = None
    category: str | None = None
    xgb: float | None = None
    graph: float | None = None
    anom_norm: float | None = None
    main_signal: str | None = None
    model_version: str | None = None
    explanation: str | None = None


class TransactionDetail(BaseModel):
    txn_id: str
    timestamp: datetime
    from_bank: int
    from_account: str
    to_bank: int
    to_account: str
    from_account_id: str
    to_account_id: str
    amount_received: float | None
    receiving_currency: str | None
    amount_paid: float | None
    payment_currency: str | None
    payment_format: str | None
    is_duplicate: bool
    dataset_version: str | None
    sender: AccountOut | None
    receiver: AccountOut | None
    has_risk_score: bool
    risk: RiskScoreOut | None


class TransactionListItem(BaseModel):
    txn_id: str
    timestamp: datetime
    from_account_id: str
    to_account_id: str
    amount_paid: float | None
    payment_currency: str | None
    payment_format: str | None
    has_risk_score: bool
    category: str | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionListItem]
    total: int
    limit: int
    offset: int


class InvestigationCreate(BaseModel):
    txn_id: str = Field(min_length=1, max_length=20)


class InvestigationOut(BaseModel):
    investigation_id: str
    txn_id: str
    status: str
    priority: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class InvestigationListResponse(BaseModel):
    items: list[InvestigationOut]
    total: int
    limit: int
    offset: int


class InvestigationEventOut(BaseModel):
    event_id: str
    investigation_id: str
    event_type: str
    event_details: dict | None = None
    created_at: datetime | None = None


class NotesUpdate(BaseModel):
    notes: str = Field(max_length=10000)


class ReportOut(BaseModel):
    investigation_id: str
    txn_id: str
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    report: dict | None = None