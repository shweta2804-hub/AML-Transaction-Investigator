# AML_PROJECT_MASTER_GUIDE.md

**Project:** AML Transaction Investigator
**Type:** AI-powered financial crime detection and investigation platform
**Document status:** Planning baseline. No implementation has started.

---

## 0. Status Legend

- **[PLANNED]**: Designed in this guide, not yet built.
- **[DONE]**: Built, tested, and approved. Only phases marked approved in the progress log may be listed here.
- **[NOT CLAIMED]**: Performance or benefit that has not been measured. Must not be stated as fact anywhere in the project.

Every metric, comparison, and result in the project must come from a reproducible experiment logged in `experiments/`. No value in this guide is a result.

---

## 1. Project Overview and Objectives

### 1.1 Problem
Rule-based AML monitoring produces high alert volumes with high false-positive rates. Analysts spend significant time per alert and write investigation narratives by hand.

### 1.2 Objectives [PLANNED]
1. Detect suspicious transactions and accounts using tabular ML, graph ML, and anomaly detection.
2. Combine these signals into a transparent hybrid risk score.
3. Generate evidence-linked investigation cases through a five-agent workflow.
4. Provide an analyst dashboard for triage, review, and audit.
5. Evaluate every component against fixed, pre-declared metrics with leakage controls.

### 1.3 Non-Goals
- Not a production compliance system and not a substitute for regulatory filing.
- No real customer data.
- No automated filing of suspicious activity reports. Human approval is required for every case decision.

### 1.4 Success Criteria
- Measured Precision@K, Recall@K, PR-AUC, F1, and false-positive rate on a held-out, time-separated test set.
- Full traceability: every agent claim links to a model output or a database row.
- Reproducible end-to-end run from a clean clone on Windows 11 with Docker.

---

## 2. System Architecture and Technology Stack

### 2.1 Architecture [PLANNED]
A **modular monolith** with clear internal boundaries:

```
Data layer      : raw files -> validated tables -> PostgreSQL
ML layer        : feature builder, tabular models, GraphSAGE, anomaly detector
Risk layer      : hybrid risk engine (scores -> case priority)
Agent layer     : LangGraph workflow, five agents, Ollama LLM
API layer       : FastAPI (REST, single service)
UI layer        : React + TypeScript dashboard
Infrastructure  : Docker Compose (api, db, frontend, optional ollama)
```

Boundaries are enforced by Python packages, not separate services. This keeps memory usage within 16 GB and avoids inter-service complexity.

### 2.2 Technology Stack

| Area | Choice | Purpose |
|---|---|---|
| Language | Python 3.11 | Core |
| Data | Pandas, NumPy | Processing |
| Classical ML | Scikit-learn, XGBoost | Baselines and tabular models |
| Deep learning | PyTorch | GraphSAGE training |
| Graph ML | PyTorch Geometric, NetworkX | Graph construction and GNN |
| API | FastAPI, Uvicorn | Backend |
| Database | PostgreSQL 16 | Persistence |
| Agents | LangGraph | Workflow orchestration |
| LLM | Ollama (small open-weight model) | Local reasoning |
| Frontend | React, TypeScript, Vite | Dashboard |
| Packaging | Docker, Docker Compose | Deployment |
| Testing | pytest, httpx, Vitest | Automated tests |

### 2.3 Environment Constraints
- Windows 11, VS Code, Python 3.11, 16 GB RAM.
- CPU-first. GPU is optional and must not be required for any test.
- Model memory budget: LLM under 4 GB resident, full stack under 10 GB.

---

## 3. Dataset Sources, Schema Validation, and Licensing

### 3.1 Sources
- **IBM AML-Data** (synthetic transactions with laundering typology labels). Source: IBM Transactions for Anti-Money Laundering, distributed via Kaggle.
- **IBM AMLSim** (open-source agent-based simulator of money-laundering networks). Source: IBM GitHub repository.

### 3.2 Licensing
- Record the exact license text and download date for each source in `data/SOURCES.md` before use.
- Do not redistribute raw datasets in the repository. Commit download scripts and checksums only.
- Verify license terms at the time of download. Do not assume license terms from this guide.

### 3.3 Schema Validation [PLANNED]
- **Do not hard-code column names from memory.** The first task in Phase 1 is to inspect the actual files and write the observed schema to `docs/dataset_schema.md`.
- Validation runs at ingestion and fails fast on:
  - missing required columns,
  - wrong types,
  - null rates above a configured threshold,
  - timestamp ordering violations,
  - label values outside the expected set.
- Validation output is saved as a JSON report per dataset version.

### 3.4 Synthetic Data Caveat
Both sources are synthetic. Results describe performance on simulated typologies and must not be presented as real-world detection rates.

---

## 4. Data Processing and Feature Engineering

### 4.1 Processing Pipeline [PLANNED]
1. Load raw files in chunks to stay within memory limits.
2. Validate schema (Section 3.3).
3. Normalize timestamps, currencies, and identifiers.
4. Write cleaned tables to PostgreSQL and versioned Parquet snapshots.

### 4.2 Feature Groups [PLANNED]
- **Transaction-level:** amount, currency, payment format, time-of-day, day-of-week, amount relative to account history.
- **Account-level (rolling windows):** transaction count, total volume, unique counterparties, in/out ratio, velocity, for multiple window sizes.
- **Graph-derived (computed from training-period graph only):** in/out degree, clustering coefficient, PageRank, fan-in and fan-out ratios, reciprocity.
- **Behavioral:** deviation from account baseline, burst indicators.

### 4.3 Rules
- Every rolling or aggregate feature must use only information available **before** the transaction timestamp.
- All scalers, encoders, and imputers are fit on the training split only.
- Feature definitions live in one module and are versioned.

---

## 5. ML and GraphSAGE Training Architecture

### 5.1 Tabular Models [PLANNED]
- Logistic Regression (linear baseline, scaled inputs).
- Random Forest (class-weighted).
- XGBoost (with `scale_pos_weight` tuned on validation only).

Each model is trained with the same splits and feature set. Hyperparameters are tuned with a fixed search budget logged in the experiment record.

### 5.2 Graph Construction [PLANNED]
- Nodes: accounts. Edges: transactions. Edge features: amount, time, payment format.
- Built with NetworkX for analysis and converted to PyTorch Geometric format for training.
- Graph is built **per time window** using only training-period edges for training.

### 5.3 GraphSAGE [PLANNED]
- Task: transaction-level edge classification (suspicious / not suspicious).
- Encoder: GraphSAGE with mean aggregation, 2 layers, neighbor sampling to fit 16 GB RAM.
- Edge predictor: MLP over concatenated endpoint embeddings and edge features.
- Loss: weighted binary cross-entropy. Training uses mini-batches with neighbor sampling.
- Seeds fixed and logged. Training must complete on CPU.

### 5.4 Model Comparison Policy
- GraphSAGE is **not** assumed to outperform tabular models.
- Report all models on identical test data with identical metrics.
- A claim that one model is better requires a statistically reported difference across repeated seeds, or a clearly stated limitation if the difference is within variance.

### 5.5 Artifacts
Each trained model saves: weights, feature list and version, hyperparameters, training data hash, and metrics JSON. Stored under `models/<model_name>/<run_id>/`.

---

## 6. Model Evaluation and Leakage Prevention

### 6.1 Splits [PLANNED]
- **Time-based split only.** Train on the earliest period, validate on the next, test on the latest. No random shuffling across time.
- A buffer gap between splits to prevent label leakage from overlapping investigation windows.
- Test set is touched once per approved experiment. Repeated test evaluation is logged and flagged.

### 6.2 Metrics
- Precision, Recall, F1
- PR-AUC (primary metric, due to class imbalance)
- Precision@K and Recall@K for the analyst budget K (value set before training and recorded)
- False-positive rate at the chosen operating threshold
- Calibration (reliability curve) for the hybrid score

### 6.3 Leakage Controls
- Feature code review checklist: no future timestamps, no target-derived aggregates.
- Graph features for training computed only from training-period edges.
- Automated test that shuffles labels and confirms metrics collapse to chance.
- Automated test that confirms feature values are unchanged when future rows are removed.

### 6.4 Reproducibility
- Fixed random seeds for NumPy, Python, PyTorch.
- Each experiment writes a record: config, data hash, git commit, metrics, runtime.
- Experiments are re-runnable with a single command.

---

## 7. Hybrid Risk Engine

### 7.1 Inputs [PLANNED]
- `p_tab`: calibrated probability from the selected tabular model.
- `p_graph`: calibrated probability from GraphSAGE edge classifier.
- `a_anom`: normalized anomaly score (e.g., Isolation Forest on account features, fit on training data).

### 7.2 Combination
- Start with a transparent weighted combination with weights chosen on the validation set.
- Calibrate combined score (isotonic or Platt) on validation data.
- Weights and calibration parameters are stored with the model artifacts.

### 7.3 Outputs
- Account-level and transaction-level risk score in [0, 1].
- Risk band: low, medium, high.
- Per-component contribution breakdown, shown to analysts.

### 7.4 Ablation Requirement
Report results for: tabular only, graph only, anomaly only, and hybrid. The hybrid claim stands only if the ablation supports it on the test set.

---

## 8. Multi-Agent Workflow and Evidence Traceability

### 8.1 Agents [PLANNED]
Orchestrated with LangGraph. Each agent is a node with defined inputs and outputs.

1. **Triage Agent:** reads the risk score and risk band, decides whether to open a case, sets priority.
2. **Evidence Agent:** queries the database for the account's transactions, counterparties, and prior alerts. Returns structured evidence records only.
3. **Pattern Analysis Agent:** interprets the evidence against typology definitions (e.g., fan-out, layering, round-tripping). Must cite model features and evidence IDs.
4. **Compliance Research Agent:** retrieves text from a locally stored, license-checked set of public AML guidance documents. Must cite document and section.
5. **Report Generation Agent:** assembles the case narrative from the outputs of the previous four agents.

### 8.2 Rules
- Agents must use **actual model predictions and database evidence**. No agent may invent transactions, amounts, dates, or counterparties.
- Every factual statement in a report carries an evidence reference (`evidence_id`, `score_id`, or `doc_citation`).
- Claims with no reference are rejected by a validation step before the report is saved.
- The LLM receives structured inputs only. It does not query external sources.

### 8.3 Evidence Traceability
- Each case stores: the input score record, each agent's input and output, every evidence ID used, the final report, and a hash of the report.
- Analysts can trace any sentence in a report to its source row.

### 8.4 Human Review
- Cases start in `pending_review`. Analyst action (`confirm`, `dismiss`, `escalate`) is recorded with user ID and timestamp.
- The system never marks a case as filed.

---

## 9. Database Schema and API Endpoints

### 9.1 Core Tables [PLANNED]
- `accounts` (account_id, first_seen, last_seen, attributes)
- `transactions` (txn_id, from_account, to_account, amount, currency, payment_format, timestamp, label_if_available, dataset_version)
- `dataset_versions` (version_id, source, hash, validation_report, created_at)
- `model_runs` (run_id, model_type, config, data_hash, git_commit, metrics, created_at)
- `risk_scores` (score_id, entity_type, entity_id, run_id, p_tab, p_graph, a_anom, hybrid_score, band, created_at)
- `cases` (case_id, entity_id, score_id, status, priority, created_at, updated_at)
- `agent_runs` (agent_run_id, case_id, agent_name, input_hash, output_json, created_at)
- `evidence` (evidence_id, case_id, source_type, source_ref, payload_json)
- `reports` (report_id, case_id, content, content_hash, created_at)
- `analyst_actions` (action_id, case_id, action, user_id, note, created_at)

Indexes: timestamps on transactions, foreign keys on all case-linked tables.

### 9.2 API Endpoints [PLANNED]
- `GET /health`
- `GET /datasets` / `POST /datasets/validate`
- `POST /experiments/run` (returns run_id; runs asynchronously)
- `GET /experiments/{run_id}`
- `GET /scores?band=high&limit=...`
- `GET /accounts/{account_id}`
- `GET /accounts/{account_id}/transactions`
- `POST /cases` (create from score_id)
- `GET /cases` / `GET /cases/{case_id}`
- `POST /cases/{case_id}/investigate` (runs LangGraph workflow)
- `GET /cases/{case_id}/evidence`
- `GET /cases/{case_id}/report`
- `POST /cases/{case_id}/actions`

All endpoints use request and response schemas (Pydantic). Errors use a consistent JSON format.

---

## 10. Frontend Modules

Built with React, TypeScript, and Vite. All views read from the API only.

1. **Dashboard:** risk-band counts, recent cases, model run status.
2. **Alert Queue:** filterable and sortable list of scores and cases.
3. **Account View:** account summary, transaction table, risk breakdown chart.
4. **Case View:** agent timeline, evidence list, report with clickable evidence references.
5. **Experiments View:** metrics per run, model comparison table, ablation results.
6. **Analyst Actions:** confirm, dismiss, escalate, with notes.

Constraints: no client-side secrets, input validation on all forms, accessible keyboard navigation.

---

## 11. Security and Testing

### 11.1 Security [PLANNED]
- Local-only by default. API bound to `127.0.0.1` unless explicitly configured.
- Secrets in `.env`, never committed. `.env.example` provided.
- Parameterized SQL only (SQLAlchemy ORM or bound parameters).
- Input validation on all API inputs. File uploads restricted by type and size.
- Dependency pinning with a lock file. Vulnerability scan with `pip-audit` and `npm audit` at each phase end.
- Analyst actions logged with user ID. Basic role field reserved for future use.
- LLM prompts contain no credentials. LLM output treated as untrusted text and validated before storage.

### 11.2 Testing [PLANNED]
- **Unit tests (pytest):** feature functions, schema validator, risk combination, evidence reference validator.
- **Leakage tests:** label shuffling, future-row removal invariance (Section 6.3).
- **Integration tests:** database migrations, API endpoints with a test database.
- **Model smoke tests:** training runs on a small fixed subsample and produces expected artifacts.
- **Agent tests:** with a fixed mock LLM, verify that reports with unreferenced claims are rejected.
- **Frontend tests (Vitest):** component rendering and API error states.
- **Coverage target:** 80% on the `core` and `risk` packages. Reported, not assumed.

---

## 12. Repository Folder Structure [PLANNED]

```
aml-investigator/
├── AML_PROJECT_MASTER_GUIDE.md
├── README.md
├── .env.example
├── .gitignore
├── docker-compose.yml
├── docs/
│   ├── dataset_schema.md
│   ├── decisions/              # architecture decision records
│   └── progress_log.md         # approved phases and actual results
├── data/
│   ├── SOURCES.md
│   ├── raw/                    # gitignored
│   └── processed/              # gitignored
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── api/                # FastAPI routers
│   │   ├── core/               # config, db, logging
│   │   ├── data/               # ingestion, validation
│   │   ├── features/           # feature builders
│   │   ├── models/             # tabular, graphsage, anomaly
│   │   ├── risk/               # hybrid risk engine
│   │   ├── agents/             # LangGraph workflow and agents
│   │   ├── evidence/           # evidence store and reference validator
│   │   └── schemas/            # Pydantic models
│   ├── migrations/
│   └── tests/
├── experiments/
│   ├── configs/
│   └── runs/                   # gitignored outputs, summaries committed
├── models/                     # gitignored artifacts
├── frontend/
│   ├── package.json
│   ├── src/
│   └── tests/
└── scripts/                    # download, validate, run experiments
```

---

## 13. Ten-Week Development Roadmap

| Week | Phase | Deliverable |
|---|---|---|
| 1 | Phase 0: Setup | Repo, environment, Docker skeleton, progress log, CI-free test runner |
| 2 | Phase 1: Data | Source download scripts, schema inspection, validation, PostgreSQL load |
| 3 | Phase 2: Features & tabular ML | Feature builder, leakage tests, LR/RF/XGBoost baselines |
| 4 | Phase 3: Evaluation | Time splits, full metric suite, experiment records, model comparison |
| 5 | Phase 4: Graph construction | NetworkX graphs, PyG conversion, graph features |
| 6 | Phase 5: GraphSAGE | Training pipeline, edge classifier, seeds and repeated runs |
| 7 | Phase 6: Hybrid risk engine | Anomaly detector, combination, calibration, ablation |
| 8 | Phase 7: Backend & agents | FastAPI endpoints, LangGraph workflow, evidence validation |
| 9 | Phase 8: Frontend | Dashboard modules, case view, experiments view |
| 10 | Phase 9: Hardening | Security review, Docker Compose, end-to-end test, documentation |

Weeks are targets. A phase advances only after approval (Section 16).

---

## 14. Phase-Wise Acceptance Criteria

Each phase closes only when every criterion is met and the results are recorded in `docs/progress_log.md`.

**Phase 0: Setup**
- Clean clone runs install and test commands without errors on Windows 11.
- Docker Compose starts an empty PostgreSQL instance.

**Phase 1: Data**
- Actual schema documented from inspected files.
- Validation report produced; invalid files rejected in a test.
- Licenses recorded in `data/SOURCES.md`.

**Phase 2: Features and tabular ML**
- Leakage tests pass (label shuffle, future-row invariance).
- Three baselines trained; metrics recorded with seeds.

**Phase 3: Evaluation**
- All metrics in Section 6.2 computed on the time-based test split.
- Experiment re-run reproduces metrics within a declared tolerance.

**Phase 4: Graph**
- Graph statistics recorded (nodes, edges, density, per window).
- Graph features verified to use training-period edges only.

**Phase 5: GraphSAGE**
- Training completes on CPU within the memory budget.
- Results over repeated seeds reported with variance. No superiority claim unless supported.

**Phase 6: Hybrid engine**
- Ablation table complete.
- Calibration curve produced.
- Hybrid claim stated only if the ablation supports it.

**Phase 7: Backend and agents**
- All endpoints in Section 9.2 pass integration tests.
- Reports with unreferenced claims are rejected in tests.
- Agent outputs reference only real evidence IDs.

**Phase 8: Frontend**
- All six modules render with live API data.
- Frontend tests pass.

**Phase 9: Hardening**
- `pip-audit` and `npm audit` reviewed.
- End-to-end run from clean clone with Docker Compose.
- README covers setup, reproduction of experiments, and known limitations.

---

## 15. Zero-Budget Strategy

- **Datasets:** free and open-source only.
- **LLM:** Ollama with a small open-weight model run locally. Kilo or Cline free-tier models may be used only for coding assistance, not in the runtime application.
- **Hosting:** local Docker only. No cloud services are required.
- **Tools:** VS Code, Git, Docker Desktop (free for personal use; verify current license terms), and open-source libraries.
- **Compute:** CPU-first. Optional free GPU (e.g., Kaggle or Colab) for experiments only, with results reproducible on CPU.
- **Rule:** no paid API, subscription, or cloud dependency may be added without an explicit decision recorded in `docs/decisions/`.

---

## 16. Cline / Kilo Coding Instructions

### 16.1 Protocol (mandatory before every phase)
1. **Read this entire guide** before starting any phase.
2. **Inspect existing files** in the repository. Do not assume the state of the project.
3. **Implement only the approved phase.** Do not start the next phase or add unrelated features.
4. **Run the tests** defined for the phase. Include the exact command and output summary.
5. **Report actual results**: test pass/fail counts, metrics from experiments, and any failures. Do not describe results that were not produced.
6. **Update `docs/progress_log.md`** with what was built, what was tested, and what remains.
7. **Stop and wait for approval** before advancing. Do not proceed to the next phase on your own.

### 16.2 Prohibitions
- Do not fabricate dataset schemas, column names, metrics, transactions, or investigation results.
- Do not claim GraphSAGE or the hybrid engine outperforms other models without experimental evidence in the repository.
- Do not hard-code assumed column names. Read them from the inspected files.
- Do not add paid APIs, cloud services, or mandatory external accounts.
- Do not let agents query data outside the provided evidence store or invent evidence.
- Do not mark cases as filed or take any final compliance action automatically.
- Do not expand scope beyond the phase, including refactors of unrelated code.
- Do not write this guide's sections into code comments or duplicate them across files. Reference the guide section instead.

### 16.3 Required Behavior
- Ask for clarification when a requirement is ambiguous rather than guessing.
- Keep changes small and reviewable. Prefer one phase per branch or commit series.
- When a test fails, report the failure and the cause. Do not weaken the test to pass.
- Record every experiment's config, seed, data hash, and commit in `experiments/runs/`.
- Use the status legend (Section 0) when reporting progress. Mark items DONE only after approval.

### 16.4 Phase Report Template
```
Phase: <number and name>
Files changed: <list>
Tests run: <command> -> <passed/failed counts>
Experiments run: <run_id, metrics summary, or "none">
Known issues: <list or "none">
Awaiting approval to advance: yes
```

---

## 17. Current Progress

- **Completed:** none.
- **Approved phases:** none.
- **Next action:** Phase 0 (Setup), pending approval to begin.
