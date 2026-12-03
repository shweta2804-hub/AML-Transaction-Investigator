# Phase 8 — LangGraph Multi-Agent AML Investigation System (Architecture)

> **Status: ARCHITECTURE / PLAN ONLY — no implementation until approved.**
> Synthetic data (IBM AML-Data HI-Small). All outputs are decision support, never proof of crime.

## 1. Existing architecture & reusable components (inspected)

| Layer | Reusable component | Location |
|---|---|---|
| Data | Chunked Parquet (accounts, transactions, labels) | `data/processed/hi_small_v1/*.parquet` |
| Features | Causal feature builder (composite identity, strict-prior) | `scripts/features.py`, `scripts/aml_pipeline.py` (`make_account_id`) |
| Tabular | XGBoost model + preprocessor | `models/phase2_v1/{models.pkl,split_metadata.json}` |
| Graph | GraphSAGE artifacts + graph cache | `models/phase4_v1/{model.pt,graph_cache.npz,run_metadata.json}` |
| Anomaly | IsolationForest + preproc | `models/phase5_v1/{models.pkl,preproc.pkl}` |
| Risk | Hybrid scores (test split) | `models/phase6_v1/transaction_scores.parquet` |
| DB | SQLAlchemy models, pooled engine, `session_scope` | `db/{config,connection,models}.py` |
| DB | Alembic migrations | `alembic/versions/0001_initial.py` |
| Infra | PostgreSQL 16 via Compose, `aml-py7` image | `docker-compose.yml`, `scripts/Dockerfile.phase7` |

**Environment facts (verified):** Ollama is **not installed** (no `~/.ollama`, no `ollama` binary). Host Python is 3.14.5; runtime is Docker `python:3.11`. No LangChain/LangGraph/Pydantic/FastAPI deps exist yet. PostgreSQL 16.15 is up on host port **5433** (5432 taken by an unrelated container).

## 2. Verified database tables & available evidence

Live schema (read-only `information_schema` query):

- **`accounts`**: `account_id`(PK), bank_id, account_number, bank_name, entity_id, entity_name. UNIQUE(bank_id, account_number). 518,581 rows.
- **`transactions`**: `txn_id`(PK), timestamp, from_bank, from_account, to_bank, to_account, from_account_id(FK), to_account_id(FK), amount_received, receiving_currency, amount_paid, payment_currency, payment_format, is_duplicate, dataset_version. 5,078,345 rows. Indexed on timestamp, from/to account id, (account id, timestamp). **No label.**
- **`transaction_risk_scores`**: `txn_id`(PK/FK), xgb, graph, anom_norm, hybrid_score, category, main_signal, explanation, model_version, created_at. **735,211 rows = TEST split only.** Indexed on category, hybrid_score.
- **`labels`**: txn_id(PK/FK), is_laundering. **Offline eval only — NOT an agent input.**
- **`investigations`**: investigation_id(uuid PK), txn_id(FK), status, priority, analyst_notes, created/updated. 0 rows.
- **`investigation_events`**: event_id(uuid PK), investigation_id(FK), event_type, event_details(jsonb), created_at. 0 rows.

**Evidence availability (critical):**
- Every transaction has full transaction + account attributes.
- **Only 735,211 / 5,078,345 transactions (14.5%) have a stored risk score.** For the rest, the Risk Agent must report "no stored score" and must NOT fabricate one.
- Per-transaction `graph`/`anom_norm` values exist **only inside `transaction_risk_scores`** (test subset). No graph/anomaly output exists for the other 85.5%.
- GraphSAGE inference per investigation is **out of scope** (needs the 3.5M-edge cache + torch; too heavy). The Graph Agent uses **DB-derived** network metrics only and must state it does not reproduce the trained model.
- No future data: all evidence queries are bounded by an explicit `as_of` cutoff (see §5).

## 3. Recommended agent design (7 nodes; 1 controller + 6 workers)

The master guide §8.1 defines 5 agents; the 7 below are a refinement that keeps every step
DB-grounded and non-redundant. The **Orchestrator is the LangGraph controller** (deterministic,
not an LLM); the other six are workers.

| # | Agent | Responsibility | Input | Output | LLM? |
|---|---|---|---|---|---|
| 1 | **Orchestrator** (controller) | Build/run the graph, route, retry once, enforce termination, prevent duplicate DB calls, write audit events | txn_id, as_of | final state | No |
| 2 | **Transaction Analysis** | Fetch txn + sender/receiver accounts; describe amount/currency/time/format; flag unusual traits from evidence only | txn_id, as_of | `TransactionFacts` | No |
| 3 | **Risk Assessment** | Load stored score if present; explain xgb/graph/anom contributions + category; explicitly mark "no stored score" otherwise; never invent a score | txn_id | `RiskFinding` | No |
| 4 | **Graph Investigation** | DB-derived counterparties, degree, fan-in/out, chains (bounded, indexed); state model-reproduction limitation | from/to account_id, as_of | `GraphFinding` | No |
| 5 | **Pattern Analysis** | Deterministic SQL/Python: repeated transfers, velocity/burst, circular-flow indicators; observed vs hypothesis | txn_id, as_of | `PatternFinding` | No |
| 6 | **Evidence Verification** | Cross-check all findings vs DB; require txn/account IDs + evidence for material claims; reject unsupported/contradictory/fabricated items | all findings | `VerificationResult` | No |
| 7 | **Report** | Assemble structured report; separate facts / model signals / hypotheses; conclusion = decision support only | verified state | `InvestigationReport` | **Yes (optional)** |

If verification rejects material claims, the Orchestrator loops **once** back to the responsible
worker (bounded), then proceeds with a "limitations" note. No infinite loops.

## 4. LangGraph workflow

```
              ┌──────────────┐
 START ──────▶│ Orchestrator │ (validate txn_id, set as_of, init state)
              └──────┬───────┘
                     ▼
          ┌────────────────────┐
          │ TransactionAnalysis│ (DB read)
          └─────────┬──────────┘
                    ▼
          ┌────────────────────┐
          │  RiskAssessment    │ (score or "none")
          └─────────┬──────────┘
                    ▼
          ┌────────────────────┐
          │ GraphInvestigation │ (DB-derived network)
          └─────────┬──────────┘
                    ▼
          ┌────────────────────┐
          │  PatternAnalysis   │ (deterministic checks)
          └─────────┬──────────┘
                    ▼
          ┌────────────────────┐      reject (bounded 1x)
          │ EvidenceVerification│◀──────────────┐
          └─────────┬──────────┘   rework       │
                    │ pass                     │
                    ▼                          │
          ┌────────────────────┐   route back ─┘
          │  Report (LLM/templ)│
          └─────────┬──────────┘
                    ▼
                  END ──▶ persist investigation + events (audited)
```

## 5. State schema (Pydantic v2)

```text
InvestigationState:
  txn_id: str
  as_of: datetime                 # cutoff; default = min(target.timestamp, created_at)
  transaction: TransactionFacts | None
  accounts: AccountFacts | None
  risk: RiskFinding | None        # has_score: bool
  graph: GraphFinding | None
  patterns: list[PatternFinding]
  evidence: list[Evidence]        # evidence_id, source, ref_ids, observed, strength
  verification: VerificationResult | None
  report: InvestigationReport | None
  errors: list[str]
  termination: "ok" | "max_retries"
```
Every `Finding` carries: `finding_id, description, evidence_source, ref_ids, observed_values,
reasoning, confidence, limitations`.

## 6. Tool & database access design

- **Read path (agents):** a dedicated **read-only** connection. Preferred: a `aml_readonly`
  Postgres role (CONNECT + USAGE + SELECT only) created by migration 0002; fallback: a session
  that issues only `SELECT` via SQLAlchemy ORM with bound parameters.
- **Write path (audited, orchestrator only):** uses existing `investigations` /
  `investigation_events` tables through a single controlled function. Agents never write.
- All queries are **parameterized** (SQLAlchemy `text()` with bound params or ORM). Result sets
  are **bounded** (`LIMIT`, indexed columns, `timestamp <= as_of`). The 5M-row table is never
  loaded into memory.
- **Prior-history rule:** "prior" evidence uses `timestamp < target.timestamp` (strictly earlier);
  network/counterparty queries use `timestamp <= as_of`. Both are explicit in SQL.

## 7. LLM integration strategy (provider-independent)

- `LLMClient` protocol: `generate(system, user, schema) -> dict`.
- Implementations:
  - `DeterministicClient` (**default**): template-based narrative from verified structured state. No model, no download, fully reproducible.
  - `OllamaClient` (optional): HTTP to `OLLAMA_HOST` (default `http://host.docker.internal:11434`), used only if `AML_LLM_PROVIDER=ollama` and reachable.
- Selection via env; **no keys committed**; `.env.example` documents placeholders.
- The LLM **only explains** retrieved evidence. It never queries the DB, runs inference, or
  invents facts. Output is validated against a Pydantic schema; **malformed output → deterministic
  fallback + flag**. Prompts contain no secrets; DB text is treated as untrusted data
  (prompt-injection defense: delimiters + "data, not instructions" + output validation + no tools).

## 8. Error handling & fallback

- Invalid txn_id → terminate with structured error (no DB writes).
- Missing risk score → Risk Agent returns `has_score=false` (not an error).
- Missing evidence → finding marked low-confidence with limitation.
- Agent exception → Orchestrator retries once, then records limitation and continues.
- Verification reject → one bounded rework loop, then report with limitations.
- LLM unavailable/malformed → deterministic report.
- Read-only violation attempt → blocked by role/permissions and logged.

## 9. Security & privacy

Parameterized SQL; read-only agents; no writes to transactions/labels/risk; secrets only in
`.env` (gitignored); no credentials/prompts in reports; LLM output validated; prompt-injection
resistant; reports are decision support, not proof.

## 10. Files to create / modify (on approval)

**Create:** `docs/phase8_architecture.md` (this), `app/agents/{__init__,state,llm,db_readonly,
evidence,nodes_*}.py`, `app/agents/orchestrator.py`, `app/agents/run_investigation.py`,
`app/schemas/phase8.py`, `scripts/Dockerfile.phase8`, `scripts/requirements_phase8.txt`,
`tests/test_phase8.py`, `alembic/versions/0002_phase8_audit.py`.
**Modify (additive only):** `.env.example` (LLM/readonly placeholders), `PROJECT_LEARNING_LOG.md`
(Task 19, after approval), `docs/progress` if present. **No Phase 1–7 code/artifacts changed.**

## 11. Dependencies & resource implications

- New deps (pinned): `langgraph`, `langchain-core`, `pydantic>=2`, `httpx`, (`psycopg2-binary`,
  `SQLAlchemy`, `alembic` already present). Pure-Python, CPU-only, no torch at runtime, no model
  downloads. Image `aml-py8` FROM `aml-py7`. Per-investigation memory is small (bounded queries).

## 12. Risks, limitations, unresolved questions

- Only 14.5% of txns have scores → most investigations are "no stored score" (by design, honest).
- GraphSAGE not re-run per investigation → Graph Agent = DB-derived only (stated limitation).
- No LLM installed → deterministic mode is the default; Ollama optional.
- Synthetic data → not real-world crime evidence.
- **Open questions for approval:** (a) keep 7 agents vs master-guide 5? (b) add migration 0002
  (audit tables `agent_runs/evidence/reports` + `aml_readonly` role) or reuse
  `investigations/investigation_events` only? (c) default LLM = deterministic (recommended) or
  attempt Ollama? (d) `as_of` default = target.timestamp (recommended) or investigation created_at?

## 13. Ordered implementation tasks (small)

1. Add deps + `Dockerfile.phase8` + `requirements_phase8.txt`; build `aml-py8`.
2. Migration 0002 (audit tables + read-only role) — **needs approval**.
3. `db_readonly.py` + `state.py` + `schemas/phase8.py` (Pydantic).
4. `llm.py` (Deterministic + Ollama) with validation/fallback.
5. Worker nodes: transaction, risk, graph, pattern (deterministic SQL).
6. `evidence.py` + verification node.
7. Report node (LLM/templated) + `orchestrator.py` (graph, retry, termination).
8. `run_investigation.py` entrypoint + audit writes.
9. `tests/test_phase8.py` (all listed cases) on `aml_test`.
10. `docs/phase8_postgresql`→`docs/phase8_agents.md`, update learning log; **no commit/push**.

---
**STOP — awaiting approval of this design before any implementation.**