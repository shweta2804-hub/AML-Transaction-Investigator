# Phase 8 — LangGraph Multi-Agent AML Investigation (Implementation)

> Synthetic data (IBM AML-Data HI-Small). Outputs are **decision support**, never proof of crime.
> Reference design: `docs/phase8_architecture.md` (approved).

## What was built
A genuine DB-grounded multi-agent workflow (LangGraph) that investigates a single transaction id.
Workers are **deterministic**; an optional local LLM (Ollama) only **explains verified evidence**
and formats the report, with a deterministic fallback. No model is retrained; no Phase 1–7 code
or artifacts were changed.

## Components (7 = 1 controller + 6 workers)
| Component | File | Role |
|---|---|---|
| Orchestrator (controller) | `app/agents/orchestrator.py` | Builds/runs the LangGraph, routes, one bounded rework loop, termination, persists after END |
| Transaction Analysis | `app/agents/workers.py::transaction_analysis` | Fetch txn + sender/receiver accounts; evidence-only unusual traits |
| Risk Assessment | `workers.py::risk_assessment` | Stored Phase 6 score or explicit "no stored score" (never invents) |
| Graph Investigation | `workers.py::graph_investigation` | DB-derived degree/counterparties/chains; states it does NOT reproduce GraphSAGE |
| Pattern Analysis | `workers.py::pattern_analysis` | Deterministic repeated-transfer / velocity / round-amount checks |
| Evidence Verification | `workers.py::evidence_verification` | Rejects findings lacking evidence; detects contradictions |
| Report | `workers.py::build_report` | Structured report; LLM explains, validates JSON, falls back |

Supporting: `app/schemas/phase8.py` (Pydantic state/evidence/findings/report),
`app/agents/db_readonly.py` (read-only access), `app/agents/persist.py` (controlled writes),
`app/agents/llm.py` (provider-independent LLM).

## Workflow
```
START -> transaction_analysis -> risk_assessment -> graph_investigation ->
pattern_analysis -> evidence_verification -> (fail & rework<1: back to pattern_analysis once)
-> report_generation -> END -> persist (investigations + investigation_events)
```
Invalid txn_id -> terminate (max_retries) with structured error, no DB writes.

## Safety properties (verified)
- **Read-only workers:** `SET TRANSACTION READ ONLY` as first statement; any write raises (tested).
- **Temporal cutoff:** all context queries use `timestamp < :target_ts` (strictly earlier);
  same-timestamp and future rows excluded (tested: from_out_degree counts prior only).
- **No label leakage:** workers never read `labels`; only `transactions/accounts/risk_scores`.
- **No invented scores:** unscored txn -> `has_score=false`, `hybrid_score=None` (tested).
- **Bounded queries:** indexed columns + `LIMIT`; 5M table never loaded into memory.
- **Parameterized SQL** everywhere (SQLAlchemy bound params).
- **Prompt-injection resistance:** DB text treated as data; deterministic conclusion unchanged (tested).
- **Auditable:** investigation + events persisted only after final state; report stored only if verified.

## LLM integration
`build_client()` selects from `AML_LLM_PROVIDER` (default `none` -> `DeterministicClient`).
`OllamaClient` (optional) posts to `OLLAMA_HOST`. `build_report` requests strict JSON, validates
with `InvestigationReport.model_validate`; on unavailable/malformed output it returns the
deterministic report (`generated_by="deterministic"`). No keys committed.

## Run
```
docker build -f scripts/Dockerfile.phase8 -t aml-py8 .
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw -e POSTGRES_DB=aml \
  aml-py8 python -m pytest -q tests/test_phase8.py
```
Programmatic use:
```python
from app.agents.orchestrator import run_investigation
state = run_investigation("<txn_id>", persist=True)   # deterministic by default
print(state.report.conclusion)
```

## Example (real transaction, deterministic)
```json
{
  "txn_id": "txn_327f00a83e367ed5",
  "risk": {"has_score": true, "category": "Low", "hybrid_score": 1.013, "main_signal": "xgb"},
  "graph": {"from_out_degree": 20, "to_in_degree": 40,
            "chain_indicators": ["possible circular flow: receiver previously sent to sender"],
            "note": "DB-derived network metrics only; does NOT reproduce the trained GraphSAGE model."},
  "patterns": [{"pattern_type": "repeated_transfer",
                "description": "Sender->receiver pair transferred 8 time(s) before the target."}],
  "verification": {"passed": true},
  "report": {"generated_by": "deterministic",
             "conclusion": "Transaction is flagged for analyst review ... not a determination of criminal activity."}
}
```

## Tests — 12 passed (`tests/test_phase8.py`, isolated `aml_test`)
Valid/invalid txn; with/without stored score; historical cutoff + same-timestamp exclusion;
graph + pattern analysis; evidence verification + bounded retry; LLM unavailable + malformed
fallback; read-only write-block; controlled persistence + audit events; prompt-injection
resistance; end-to-end (scored and unscored).

## Risk-score consistency audit (2026-12-03)
Audited `txn_327f00a83e367ed5` against the DB and the Risk Agent:
- DB `transaction_risk_scores`: `hybrid_score=1.0129774808883667`, `category=Low`, `xgb=0.010129774920642376`, `graph=0.011785488575696945`, `anom_norm=0.8877556324005127`, `model_version=phase6_v1`.
- Risk Agent output: identical `hybrid_score` and `category` (**exact match**, no normalization/scaling/rounding/conversion). Score is within the documented 0–100 range (Phase 6 `score100 = combined*100`, category cuts 50/75/90).
- Unscored txn `txn_c45606a839015ce1`: `has_score=false`, `hybrid_score=None`, `category=None` (no invented score).
- Regression test added: `tests/test_phase8.py::test_risk_score_matches_db_exactly` (asserts exact DB↔agent equality + 0–100 range). No Phase 1–7 artifacts or model outputs were modified.

## Known limitations
- Risk scores cover only the test split (14.5% of txns); most investigations report "no stored score".
- Graph Agent = DB-derived only; GraphSAGE inference is not run per investigation.
- No LLM installed -> deterministic reports are the default.
- Synthetic data; findings are not real-world crime evidence.
- Same-timestamp exclusion can hide legitimate same-instant context (by design, for temporal safety).

## Remaining work
Phase 9/10 (hardening, API/UI) not started. No commit/push performed.