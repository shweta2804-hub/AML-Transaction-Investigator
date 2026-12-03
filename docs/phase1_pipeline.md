# Phase 1 — Data Validation & Cleaning Pipeline (Implementation)

**Status:** DONE — executed in the verified Docker `python:3.11-slim` environment.
**Dataset version:** `hi_small_v1`
**Raw inputs (read-only, unmodified):** `data/raw/aml_data/HI-Small_Trans.csv`, `HI-Small_accounts.csv`

---

## 1. Files

| File | Role |
|---|---|
| `scripts/aml_pipeline.py` | Reusable pipeline: validation, timestamp parsing, dedupe, IDs, label isolation, Parquet writing, reporting. |
| `scripts/run_phase1_pipeline.py` | Thin runner; prints summary, exits non-zero on FAIL. |
| `scripts/requirements_phase1.txt` | Pinned deps: pandas 3.1.2, pyarrow 26.0.1, pytest 8.4.2. |
| `tests/test_aml_pipeline.py` | 9 unit tests (schema, timestamps, duplicates, id stability, label isolation). |
| `reports/phase1_validation_report.md` | Human-readable validation report (generated). |
| `data/processed/hi_small_v1/validation_report.json` | Machine-readable report (generated). |
| `data/processed/hi_small_v1/*.parquet` | Cleaned outputs (generated, gitignored). |

## 2. Pipeline stages

1. **Chunked ingestion** — `pd.read_csv(..., chunksize=500_000, dtype=...)`; never loads the full 5.1M-row table. Each chunk is validated, normalized, and appended to a Parquet writer, so peak memory stays bounded.
2. **Schema validation (fail-fast)** — checks all 11 transaction / 5 account columns exist (master guide 3.3). Missing columns raise `SchemaError`.
3. **Timestamp normalization** — `YYYY/MM/DD HH:MM` → `datetime64[ns]`; unparseable values raise `ValidationError`. Observed range 2022-09-01 → 2022-09-18 16:18.
4. **Duplicates** — content hash (SHA-256, 64-bit prefix) tracked across chunks; 2nd+ identical rows flagged `is_duplicate=True`. **Rows are kept, never discarded.**
5. **Missing values** — null counts accumulated per raw column; any rate above threshold fails validation. (Observed: 0 nulls everywhere.)
6. **Stable IDs** — see §3.
7. **Label isolation** — `is_laundering` written only to `labels.parquet` (keyed by `txn_id`); the serving table `transactions_clean.parquet` has **no** label column (asserted in the report).
8. **Outputs** — Snappy-compressed Parquet; JSON + Markdown reports with actual counts and file sizes.

## 3. Stable ID generation (documented logic)

- **Transaction:** `txn_id = "txn_" + sha256(f"{row_index}|" + content_key)[:16]`, where `content_key` joins the 11 raw values with a unit separator.
  - Deterministic for the immutable raw file and its row order.
  - `row_index` guarantees uniqueness even for the 9 identical-content duplicate rows, so `txn_id` is a valid primary key.
- **Account:** `account_id = "acct_" + sha256(f"{bank_id}|{account_number}")[:16]`.

## 4. Memory strategy

- Chunk size 500k rows; only small aggregates (counts, a 64-bit-hash set) are retained.
- Parquet columnar output lets later stages read only needed columns.
- Ran within Docker's ~7.648 GiB allocation without issue.

## 5. Actual results (2026-12-02)

```
status          : PASS
txn rows        : 5,078,345
duplicates      : 9 (flagged, kept)
accounts rows   : 518,581
timestamp range : 2022-09-01 00:00:00 -> 2022-09-18 16:18:00
label counts    : {'0': 5073168, '1': 5177}
transactions_clean.parquet: 220,641,379 bytes
labels.parquet            :  87,322,718 bytes
accounts_clean.parquet    :  21,493,977 bytes
tests: 9 passed
```

## 6. Commands

```
docker run --rm -v "<proj>/scripts:/app/scripts" -v "<proj>/tests:/app/tests" \
  -v "<proj>/data:/app/data" -v "<proj>/reports:/app/reports" -w /app python:3.11-slim \
  sh -c "pip install --quiet -r scripts/requirements_phase1.txt && python scripts/run_phase1_pipeline.py && python -m pytest -q tests"
```

## 7. Notes / limitations

- Dataset is **synthetic**; figures describe simulated typologies only.
- No model training performed (out of scope).
- Raw files verified unchanged (sizes + SHA-256 match `data/SOURCES.md`).
- `HI-Small_Patterns.txt` is documented but not parsed in this phase (no structured schema).