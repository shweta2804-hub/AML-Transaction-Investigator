"""initial AML operational schema (accounts, transactions, risk, labels, cases)

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-03

Indexes are added deliberately (not indiscriminately); rationale per index:
- transactions(timestamp): time-window / chronological investigation queries.
- transactions(from_account_id), transactions(to_account_id): account-centric lookups.
- transactions(from_account_id, timestamp) / (to_account_id, timestamp): an account's
  transaction timeline ordered in time (composite, covers both filter + sort).
- transaction_risk_scores(category): filter/segment by risk band.
- transaction_risk_scores(hybrid_score): rank/ORDER BY score, top-K alerts.
- investigations(status): queue views by status.
- investigations(txn_id): link a transaction to its investigation(s).
- investigation_events(investigation_id): audit timeline per investigation.
- accounts(bank_id) is covered by the UNIQUE(bank_id, account_number) index.

ID widths: txn_id = 'txn_' + 16 hex = 20 chars; account_id = 'acct_' + 16 hex = 21 chars.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("account_id", sa.String(21), primary_key=True),
        sa.Column("bank_id", sa.Integer(), nullable=False),
        sa.Column("account_number", sa.String(64), nullable=False),
        sa.Column("bank_name", sa.String(128)),
        sa.Column("entity_id", sa.String(64)),
        sa.Column("entity_name", sa.String(128)),
        sa.UniqueConstraint("bank_id", "account_number", name="uq_accounts_bank_number"),
    )

    op.create_table(
        "transactions",
        sa.Column("txn_id", sa.String(20), primary_key=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("from_bank", sa.Integer(), nullable=False),
        sa.Column("from_account", sa.String(64), nullable=False),
        sa.Column("to_bank", sa.Integer(), nullable=False),
        sa.Column("to_account", sa.String(64), nullable=False),
        sa.Column("from_account_id", sa.String(21),
                  sa.ForeignKey("accounts.account_id"), nullable=False),
        sa.Column("to_account_id", sa.String(21),
                  sa.ForeignKey("accounts.account_id"), nullable=False),
        sa.Column("amount_received", sa.Float()),
        sa.Column("receiving_currency", sa.String(32)),
        sa.Column("amount_paid", sa.Float()),
        sa.Column("payment_currency", sa.String(32)),
        sa.Column("payment_format", sa.String(32)),
        sa.Column("is_duplicate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dataset_version", sa.String(32), nullable=False),
    )
    op.create_index("ix_transactions_timestamp", "transactions", ["timestamp"])
    op.create_index("ix_transactions_from_account_id", "transactions", ["from_account_id"])
    op.create_index("ix_transactions_to_account_id", "transactions", ["to_account_id"])
    op.create_index("ix_transactions_from_account_ts", "transactions",
                    ["from_account_id", "timestamp"])
    op.create_index("ix_transactions_to_account_ts", "transactions",
                    ["to_account_id", "timestamp"])

    op.create_table(
        "transaction_risk_scores",
        sa.Column("txn_id", sa.String(20),
                  sa.ForeignKey("transactions.txn_id"), primary_key=True),
        sa.Column("xgb", sa.Float()),
        sa.Column("graph", sa.Float()),
        sa.Column("anom_norm", sa.Float()),
        sa.Column("hybrid_score", sa.Float()),
        sa.Column("category", sa.String(16)),
        sa.Column("main_signal", sa.String(16)),
        sa.Column("explanation", sa.Text()),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_risk_category", "transaction_risk_scores", ["category"])
    op.create_index("ix_risk_hybrid_score", "transaction_risk_scores", ["hybrid_score"])

    op.create_table(
        "labels",
        sa.Column("txn_id", sa.String(20),
                  sa.ForeignKey("transactions.txn_id"), primary_key=True),
        sa.Column("is_laundering", sa.Integer(), nullable=False),
    )

    op.create_table(
        "investigations",
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("txn_id", sa.String(20),
                  sa.ForeignKey("transactions.txn_id"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("analyst_notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_investigations_status", "investigations", ["status"])
    op.create_index("ix_investigations_txn_id", "investigations", ["txn_id"])

    op.create_table(
        "investigation_events",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("investigations.investigation_id"), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("event_details", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_events_investigation_id", "investigation_events", ["investigation_id"])


def downgrade() -> None:
    op.drop_table("investigation_events")
    op.drop_table("investigations")
    op.drop_table("labels")
    op.drop_index("ix_risk_hybrid_score", table_name="transaction_risk_scores")
    op.drop_index("ix_risk_category", table_name="transaction_risk_scores")
    op.drop_table("transaction_risk_scores")
    op.drop_index("ix_transactions_to_account_ts", table_name="transactions")
    op.drop_index("ix_transactions_from_account_ts", table_name="transactions")
    op.drop_index("ix_transactions_to_account_id", table_name="transactions")
    op.drop_index("ix_transactions_from_account_id", table_name="transactions")
    op.drop_index("ix_transactions_timestamp", table_name="transactions")
    op.drop_table("transactions")
    op.drop_table("accounts")