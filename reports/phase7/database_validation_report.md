# Phase 7 — Database Validation Report

**Status:** PASS

## Source vs DB row counts

| Table | Source (Parquet) | DB | Inserted | Skipped |
|---|---|---|---|---|
| accounts | 518,581 | 518,581 | 518,581 | 0 |
| transactions | 5,078,345 | 5,078,345 | 5,078,345 | 0 |
| transaction_risk_scores | 735,211 | 735,211 | 735,211 | 0 |
| labels | 5,078,345 | 5,078,345 | 5,078,345 | 0 |

## Duplicates

- transactions_is_duplicate_true: 9
- accounts_dup_bank_number: 0

## Nulls / invalid

- txn_null_id: 0
- txn_null_ts: 0
- risk_null_score: 0
- risk_category_out_of_set: 0

## Referential integrity (orphans, expect 0)

- txn_from_orphan: 0
- txn_to_orphan: 0
- risk_orphan: 0
- labels_orphan: 0

## Risk-score consistency vs Phase 6 artifact

- checked=735,211 mismatches=0 missing_in_db=0 consistent=True

## Indexes

- `accounts_pkey`: `CREATE UNIQUE INDEX accounts_pkey ON public.accounts USING btree (account_id)`
- `alembic_version_pkc`: `CREATE UNIQUE INDEX alembic_version_pkc ON public.alembic_version USING btree (version_num)`
- `investigation_events_pkey`: `CREATE UNIQUE INDEX investigation_events_pkey ON public.investigation_events USING btree (event_id)`
- `investigations_pkey`: `CREATE UNIQUE INDEX investigations_pkey ON public.investigations USING btree (investigation_id)`
- `ix_events_investigation_id`: `CREATE INDEX ix_events_investigation_id ON public.investigation_events USING btree (investigation_id)`
- `ix_investigations_status`: `CREATE INDEX ix_investigations_status ON public.investigations USING btree (status)`
- `ix_investigations_txn_id`: `CREATE INDEX ix_investigations_txn_id ON public.investigations USING btree (txn_id)`
- `ix_risk_category`: `CREATE INDEX ix_risk_category ON public.transaction_risk_scores USING btree (category)`
- `ix_risk_hybrid_score`: `CREATE INDEX ix_risk_hybrid_score ON public.transaction_risk_scores USING btree (hybrid_score)`
- `ix_transactions_from_account_id`: `CREATE INDEX ix_transactions_from_account_id ON public.transactions USING btree (from_account_id)`
- `ix_transactions_from_account_ts`: `CREATE INDEX ix_transactions_from_account_ts ON public.transactions USING btree (from_account_id, "timestamp")`
- `ix_transactions_timestamp`: `CREATE INDEX ix_transactions_timestamp ON public.transactions USING btree ("timestamp")`
- `ix_transactions_to_account_id`: `CREATE INDEX ix_transactions_to_account_id ON public.transactions USING btree (to_account_id)`
- `ix_transactions_to_account_ts`: `CREATE INDEX ix_transactions_to_account_ts ON public.transactions USING btree (to_account_id, "timestamp")`
- `labels_pkey`: `CREATE UNIQUE INDEX labels_pkey ON public.labels USING btree (txn_id)`
- `transaction_risk_scores_pkey`: `CREATE UNIQUE INDEX transaction_risk_scores_pkey ON public.transaction_risk_scores USING btree (txn_id)`
- `transactions_pkey`: `CREATE UNIQUE INDEX transactions_pkey ON public.transactions USING btree (txn_id)`
- `uq_accounts_bank_number`: `CREATE UNIQUE INDEX uq_accounts_bank_number ON public.accounts USING btree (bank_id, account_number)`

> Source/DB counts are from actual Parquet metadata and SQL count(*) queries.