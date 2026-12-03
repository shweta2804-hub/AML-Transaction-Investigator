"""SQLAlchemy 2.0 models for the AML operational schema.

Design rules honoured:
- Composite account identity preserved: account_id = 'acct_'+sha256(bank_id|account_number).
- Operational tables carry NO AML label; labels live in their own table (offline eval only).
- Risk scores reference transactions by txn_id (FK), never by row order.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, String,
                        Text, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    account_id: Mapped[str] = mapped_column(String(21), primary_key=True)
    bank_id: Mapped[int] = mapped_column(Integer, nullable=False)
    account_number: Mapped[str] = mapped_column(String(64), nullable=False)
    bank_name: Mapped[str | None] = mapped_column(String(128))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    entity_name: Mapped[str | None] = mapped_column(String(128))
    __table_args__ = (UniqueConstraint("bank_id", "account_number", name="uq_accounts_bank_number"),)


class Transaction(Base):
    __tablename__ = "transactions"
    txn_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    from_bank: Mapped[int] = mapped_column(Integer, nullable=False)
    from_account: Mapped[str] = mapped_column(String(64), nullable=False)
    to_bank: Mapped[int] = mapped_column(Integer, nullable=False)
    to_account: Mapped[str] = mapped_column(String(64), nullable=False)
    from_account_id: Mapped[str] = mapped_column(ForeignKey("accounts.account_id"), nullable=False)
    to_account_id: Mapped[str] = mapped_column(ForeignKey("accounts.account_id"), nullable=False)
    amount_received: Mapped[float | None] = mapped_column(Float)
    receiving_currency: Mapped[str | None] = mapped_column(String(32))
    amount_paid: Mapped[float | None] = mapped_column(Float)
    payment_currency: Mapped[str | None] = mapped_column(String(32))
    payment_format: Mapped[str | None] = mapped_column(String(32))
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)

    risk_score = relationship("TransactionRiskScore", back_populates="transaction", uselist=False)


class TransactionRiskScore(Base):
    __tablename__ = "transaction_risk_scores"
    txn_id: Mapped[str] = mapped_column(ForeignKey("transactions.txn_id"), primary_key=True)
    xgb: Mapped[float | None] = mapped_column(Float)
    graph: Mapped[float | None] = mapped_column(Float)
    anom_norm: Mapped[float | None] = mapped_column(Float)
    hybrid_score: Mapped[float | None] = mapped_column(Float)
    category: Mapped[str | None] = mapped_column(String(16))
    main_signal: Mapped[str | None] = mapped_column(String(16))
    explanation: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    transaction = relationship("Transaction", back_populates="risk_score")


class Label(Base):
    """Offline evaluation labels — deliberately separate from operational data."""
    __tablename__ = "labels"
    txn_id: Mapped[str] = mapped_column(ForeignKey("transactions.txn_id"), primary_key=True)
    is_laundering: Mapped[int] = mapped_column(Integer, nullable=False)


class Investigation(Base):
    __tablename__ = "investigations"
    investigation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    txn_id: Mapped[str] = mapped_column(ForeignKey("transactions.txn_id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    analyst_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    events = relationship("InvestigationEvent", back_populates="investigation",
                          cascade="all, delete-orphan")


class InvestigationEvent(Base):
    __tablename__ = "investigation_events"
    event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    investigation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("investigations.investigation_id"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    event_details: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    investigation = relationship("Investigation", back_populates="events")