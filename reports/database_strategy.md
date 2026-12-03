# Database Strategy Report — Phase 0 Assessment (Task 5)

**Project:** AML Transaction Investigator
**Assessment date:** 2026-12-02
**Assessor:** Cline
**Status:** Assessment complete — design only, no implementation

---

## 1. Core pipeline rule (per task instruction)

**Do not load raw data directly into PostgreSQL.**

Recommended pipeline:

```
Raw CSV → Validation → Cleaned Parquet → Feature Engineering → PostgreSQL
```

Each stage produces a distinct artifact:
1. **Raw CSV** — immutable download, stored in `data/raw/` (gitignored), never committed.
2. **Validation** — schema validation report (JSON) per dataset version; invalid files rejected.
3. **Cleaned Parquet** — versioned snapshot in `data/processed/` (gitignored); the durable, queryable intermediate.
4. **Feature Engineering** — feature matrices built from Parquet, scalers/encoders fit on training split only.
5. **PostgreSQL** — structured, relational store for serving the API, cases, scores, and audit.

---

## 2. What goes in PostgreSQL vs. Parquet

### PostgreSQL (serving, relational, ACID, indexed)

| Table | Contents | Rationale |
|---|---|---|
| `accounts` | account_id, first_seen, last_seen, attributes | Core entity; queried by API |
| `transactions` | txn_id, from_account, to_account, amount, currency, payment_format, timestamp, label_if_available, dataset_version | Indexed on timestamp; foreign-key links |
| `dataset_versions` | version_id, source, hash, validation_report, created_at | Lineage + reproducibility |
| `model_runs` | run_id, model_type, config, data_hash, git_commit, metrics, created_at | Experiment registry |
| `risk_scores` | score_id, entity_type, entity_id, run_id, p_tab, p_graph, a_anom, hybrid_score, band, created_t
| `cases` | case_id, entity_id, score_id, status, priority, created_at, updated_at | Case management |
| `agent_runs` | agent_run_id, case_id, agent_name, input_hash, output_json, created_at | Agent traceability |
| `evidence` | evidence_id, case_id, source_type, source_ref, payload_json | Evidence records |
| `reports` | report_id, case_id, content, content_hash, created_at | Final narratives |
| `analyst_actions` | action_id, case_id, action, user_id, note, created_at | Audit trail |

Indexes: timestamps on `transactions`; foreign keys on all case-linked tables (guide Section 9.1).

### Parquet (snapshots, features, artifacts — NOT in PostgreSQL)

| Artifact | Location | Rationale |
|---|---|---|
| Raw CSV download | `data/raw/` (gitignored) | Immutable source; never committed |
| Validation report JSON | `data/processed/` or `experiments/runs/` | Per-version validation output |
| Cleaned snapshots | `data/processed/` (gitignored, versioned Parquet) | Columnar, compressed, fast reload |
| Feature matrices (train/val/test) | `data/processed/` Parquet | Model inputs; versioned with feature def |
| Scalers/encoders/imputers | `models/<name>/<run_id/>` | Fit on training only; persisted artifacts |
| Model weights (tabular + GraphSAGE) | `models/<name>/<run_id/>` | Binary artifacts; not DB |
| Experiment metrics JSON | `experiments/runs/<run_id>/` | Reproducibility record |
| Graph edges per time window | `data/processed/` Parquet or ephemeral | Rebuilt per window; training-period only |

---

## 3. Why this separation

1. **Reproducibility:** Raw CSV + checksums + validation report let anyone rebuild from source without re-downloading.
2. **Memory:** Parquet columnar reads let the API/model code load only needed columns; PostgreSQL holds only serving-ready rows.
3. **Audit traceability:** `dataset_versions.hash` + `validation_report` link every model run to the exact data it saw.
4. **Leakage control:** Feature engineering reads from time-ordered Parquet snapshots; PostgreSQL serves only committed, validated rows.
5. **Git hygiene:** Raw data and large Parquet/model artifacts are gitignored; only download scripts, checksums, schema, and experiment summaries are committed (guide Sections 3.2/5.5/12).

---

## 4. Ingestion flow (Phase 1)

1. Download script fetches raw CSV to `data/raw/`; writes SHA-256 + download date to `data/SOURCES.md`.
2. Schema validator reads CSV header, compares to `docs/dataset_schema.md`, fails fast on missing columns/wrong types/high null rates/timestamp violations/out-of-set labels.
3. Validator writes JSON validation report.
4. Chunked reader writes validated rows to versioned Parquet in `data/processed/`.
5. Feature builder reads Parquet (training split only for fitting scalers), writes feature matrices.
6. Cleaned, feature-ready tables loaded into PostgreSQL for API/query serving.

Raw CSV is never loaded directly into PostgreSQL.

---

## 5. Summary

- PostgreSQL holds serving entities: accounts, transactions, dataset/model/risk/case/evidence/report/action tables with timestamps and foreign keys.
- Parquet holds raw snapshots, cleaned data, feature matrices, and model artifacts — outside the DB and outside git.
- Pipeline is strictly unidirectional: Raw CSV → Validation → Cleaned Parquet → Feature Engineering → PostgreSQL.
- No database changes made; this is a design for Phase 1.
