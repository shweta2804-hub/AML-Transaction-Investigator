# PROJECT_LEARNING_LOG.md

**Project:** AML Transaction Investigator
**Purpose:** Permanent learning journal for the developer building this AI-powered financial crime detection platform
**Created:** 2026-12-02
**Last updated:** 2026-12-02 (review-to-implementation update)
**Status:** Active — must be updated after every completed development task or phase

> **Accuracy note:** This log separates what is **DONE** (executed and verified), **BLOCKED** (attempted, failed), **PLANNED** (designed, not built), and **UNVERIFIED** (claimed without saved execution evidence). The dataset is **synthetic**; no result here establishes real-world banking performance.

---

## 0. Status Legend

| Tag | Meaning |
|---|---|
| **DONE** | Successfully completed and verified with real output. |
| **BLOCKED** | Attempted but unsuccessful (e.g., OS policy prevented it). |
| **PLANNED** | Designed or intended; **not implemented**. |
| **UNVERIFIED** | Asserted in a report but **lacking saved execution evidence**. |

---

## 1. Project Overview

### What we are building
The **AML Transaction Investigator** is an AI-powered financial crime detection and investigation platform. It is intended to detect suspicious money-laundering transactions and accounts using three detection approaches:

1. **Tabular ML** — Logistic Regression, Random Forest, and XGBoost classifiers trained on transaction features. *(PLANNED)*
2. **Graph ML** — GraphSAGE (a Graph Neural Network) that learns from account-to-account transaction networks. *(PLANNED; currently BLOCKED on native Windows)*
3. **Anomaly detection** — Isolation Forest on account-level behavioral features. *(PLANNED)*

These three signals are intended to be combined into a **transparent hybrid risk score** with per-component breakdowns. A five-agent workflow (orchestrated by LangGraph) is intended to generate evidence-linked investigation cases, and a React/TypeScript dashboard is intended to let analysts triage, review, and audit cases. *(All PLANNED — none implemented.)*

### Why we are building it
Rule-based AML monitoring produces high alert volumes with high false-positive rates. Analysts spend significant time per alert and write investigation narratives by hand. This project aims to reduce false positives, speed up investigations, and provide full traceability — every agent claim should link to a model output or a database row.

### Key constraints (from master guide)
- **Not a production compliance system** — no automated SAR filing, human approval required for every case decision.
- **No real customer data** — only synthetic datasets (IBM AML-Data and IBM AMLSim).
- **Zero-budget** — free/open-source datasets, local Ollama LLM, local Docker only, no paid APIs.
- **CPU-first** — GPU optional, not required for any test.
- **16 GB RAM** — full stack under 10 GB, LLM under 4 GB.

> The master guide `AML_PROJECT_MASTER_GUIDE.md` is **not present in the project workspace**. A copy exists outside the project at `C:\Users\shwet\Downloads\AML_PROJECT_MASTER_GUIDE.md`. This log therefore relies on the six reports, `docs/dataset_schema.md`, `data/SOURCES.md`, and the scripts.

---

## 2. Project Architecture (PLANNED — not built)

### High-level modular monolith

```
Data layer      : raw files -> validated tables -> PostgreSQL
ML layer        : feature builder, tabular models, GraphSAGE, anomaly detector
Risk layer      : hybrid risk engine (scores -> case priority)
Agent layer     : LangGraph workflow, five agents, Ollama LLM
API layer       : FastAPI (REST, single service)
UI layer        : React + TypeScript dashboard
Infrastructure  : Docker Compose (api, db, frontend, optional ollama)
```

### Component responsibilities

| Layer | Responsibility | Key technologies | Status |
|---|---|---|---|
| Data | Ingest raw CSV, validate schema, write cleaned Parquet, load to PostgreSQL | pandas, pyarrow, PostgreSQL 16 | PLANNED |
| ML | Build features, train LR/RF/XGBoost, train GraphSAGE, train anomaly detector | scikit-learn, xgboost, PyTorch, PyTorch Geometric, NetworkX | PLANNED (PyTorch BLOCKED natively) |
| Risk | Combine tabular + graph + anomaly scores into hybrid risk score | Calibration (isotonic/Platt), weighted combination | PLANNED |
| Agent | Five-agent LangGraph workflow | LangGraph, Ollama (local LLM) | PLANNED |
| API | REST endpoints | FastAPI, Uvicorn, Pydantic | PLANNED |
| UI | Dashboard, alert queue, case view, experiments view | React, TypeScript, Vite | PLANNED |
| Infrastructure | Docker Compose orchestration | Docker, Docker Compose | PLANNED |

### Data flow (PLANNED)

1. Raw CSV files are downloaded to `data/raw/` (gitignored, never committed). **[DONE for HI-Small]**
2. Schema validator checks columns, types, null rates, timestamp ordering, label values. *(PLANNED)*
3. Validated data is written to cleaned Parquet snapshots in `data/processed/` (gitignored). *(PLANNED)*
4. Feature engineering reads Parquet, builds rolling-window and graph-derived features (training-period data only). *(PLANNED)*
5. Models are trained on training split; scalers/encoders fit on training only. *(PLANNED)*
6. Risk scores are computed and stored in PostgreSQL. *(PLANNED)*
7. LangGraph workflow creates cases from scores, gathers evidence, generates reports. *(PLANNED)*
8. Analysts review cases via the React dashboard, take actions. *(PLANNED)*

### Boundaries
Boundaries are intended to be enforced by **Python packages**, not separate services, to keep memory within 16 GB. The API is intended to be a single FastAPI service. *(PLANNED)*

---

## 3. Beginner-Friendly Concept Primer

This section explains the technical ideas used later, in plain language. Each concept is referenced (not repeated) in the task entries.

### 3.1 AML and transaction monitoring
**AML (Anti-Money Laundering)** is the set of rules and systems banks use to stop criminals from disguising illegal money as legitimate. **Transaction monitoring** watches the flow of money between accounts and flags patterns that look suspicious (e.g., many small deposits that are quickly moved out — "layering"). The goal is to catch the small fraction of truly bad activity without drowning analysts in false alarms.

### 3.2 Synthetic datasets
A **synthetic dataset** is generated by a computer simulation, not collected from real people. IBM AML-Data was produced by a virtual-world model with "good" and "bad" actors. Synthetic data is safe to share (no real customer privacy) and has known ground-truth labels, but **results on it describe simulated behavior only** — they do not prove how a model would perform on real bank data.

### 3.3 Class imbalance
**Class imbalance** means one category is far rarer than another. Here, only **5,177 of 5,078,345 transactions (about 0.102%)** are labeled laundering. A model that always predicts "not laundering" would be 99.898% accurate yet useless. This is why accuracy alone is misleading and why we use metrics like precision, recall, PR-AUC, and techniques like `scale_pos_weight` and resampling.

### 3.4 Data validation and Parquet
**Data validation** checks that a file has the expected columns, types, ranges, and label values before use, failing fast on problems. **Parquet** is a compressed, columnar file format: instead of reading every column, code can load only the columns it needs, which saves memory and time — important on a 16 GB machine. The pipeline is designed as Raw CSV → Validation → Cleaned Parquet → Features → PostgreSQL.

### 3.5 Feature engineering and data leakage
**Feature engineering** turns raw columns into model inputs (e.g., rolling transaction counts per account, amount ratios). **Data leakage** is when information from the future (or from the test set) sneaks into training, making results look better than reality. We prevent it by fitting scalers/encoders on the **training split only** and by using **time-based splits** with a buffer gap.

### 3.6 Logistic Regression, Random Forest, and XGBoost
- **Logistic Regression (LR):** a simple, interpretable linear classifier; outputs a probability. Good baseline.
- **Random Forest (RF):** an ensemble of many decision trees; captures non-linear patterns; robust.
- **XGBoost:** a gradient-boosted tree ensemble that builds trees sequentially to correct errors; often the strongest tabular baseline. `scale_pos_weight` helps with imbalance.

### 3.7 Graphs, GraphSAGE, and message passing
A **graph** is nodes (accounts) connected by edges (transactions). **GraphSAGE** is a Graph Neural Network that learns a vector ("embedding") for each node by **message passing**: each node repeatedly aggregates information from its neighbors. This captures network structure (e.g., a fan-in/fan-out laundering ring) that row-by-row models miss. It requires **PyTorch / PyTorch Geometric**.

### 3.8 Anomaly detection and Isolation Forest
**Anomaly detection** finds unusual behavior without needing labels. **Isolation Forest** builds random trees that isolate points; anomalies are easier to isolate (shorter paths), so they get higher anomaly scores. It is useful for catching novel patterns not seen in training.

### 3.9 Hybrid risk scoring
A **hybrid risk score** combines the tabular, graph, and anomaly signals into one score with a per-component breakdown, so an analyst sees *why* something was flagged. Calibration (isotonic/Platt) aligns scores to probabilities; weights combine them transparently.

### 3.10 Multi-agent systems and LangGraph
A **multi-agent system** splits a complex job among specialized agents (e.g., triage, evidence, pattern analysis, compliance research, report generation). **LangGraph** is a library for orchestrating such agents as a stateful graph workflow. **Ollama** runs a local LLM for the agents (zero-budget, no cloud).

### 3.11 FastAPI, PostgreSQL, React, and Docker
- **FastAPI:** a Python web framework for building REST APIs quickly, with automatic validation via Pydantic.
- **PostgreSQL:** a relational database that stores accounts, transactions, scores, cases, and audit records with ACID guarantees.
- **React + TypeScript:** a component-based UI framework; TypeScript adds static types.
- **Docker:** packages an app and its dependencies into a **container** that runs the same everywhere. **Docker Compose** runs multiple containers (api, db, frontend, optional ollama) together. On Windows, Docker Desktop uses **WSL2** (a real Linux kernel) so Linux containers run unmodified.

---

## 4. Development Journey (Chronological)

Each entry uses the mandatory format: What / Why / Why now / Technologies / Actual output & meaning / Errors & handling / Decisions & alternatives / Remember / Interview Q&A.

---

### Task 1 — Environment Inspection (Phase 0) — **DONE**

- **What we did:** Checked Python, Git, Docker, RAM, CPU, installed ML libraries, and missing dependencies on the Windows machine.
- **Why it was necessary:** Confirm the environment meets constraints (Python 3.11, 16 GB RAM, Docker) before writing code.
- **Why at this stage:** Phase 0 is setup; environment validation must precede implementation.
- **Technologies/concepts:** Windows 11, Python venvs, Git, Docker Desktop, pip, ML library versions.
- **Actual output & meaning:**
  - Python **3.14.5** (user-local) — mismatch vs. required 3.11.
  - Git **2.54.0**; Docker client **29.7.2** (daemon initially **not running**).
  - RAM **16 GB** (2×8 GB DDR4-3200), CPU **i7-1165G7** (4 cores / 8 threads).
  - Global libs present: pandas 3.0.3, numpy 2.4.6, scikit-learn 1.9.0, xgboost 3.2.0, fastapi 0.142.2, pyarrow 24.0.0, pytest 8.4.2.
  - Missing: torch, torch_geometric, networkx, langgraph, ollama client.
  - SQLAlchemy import fails (DLL blocked by Windows Application Control).
  - Meaning: hardware is adequate; Python version is newer than required; an OS-level DLL policy blocks some packages.
- **Errors & handling:** `ImportError: DLL load failed while importing _result_cy: An Application Control policy has blocked this file` — a Windows security policy, not a Python bug. Mitigation: prefer psycopg2, or run in Docker (see Task 9, still UNVERIFIED).
- **Decisions & alternatives:** Do not modify global Python; use isolated venvs. If cp314 wheels are missing, install Python 3.11 side-by-side.
- **Remember:** Always verify the real environment; OS security policy can block DLLs regardless of Python version.
- **Interview Q&A:**
  - *Why a venv instead of global Python?* Isolation of dependencies, no version conflicts, no system changes.
  - *What is WinError 4551?* Windows Application Control blocked a DLL — a policy block, not a package defect.

---

### Task 2 — Python Virtual Environments — **DONE** (torch import **BLOCKED**)

- **What we did:** Created `.venv` (Python 3.14.5) and `.venv311` (Python 3.11.9) and installed ML packages into both.
- **Why it was necessary:** Test whether PyTorch/PyG work on 3.14 vs 3.11 without touching global Python.
- **Why at this stage:** Python 3.14 is very new; wheel availability had to be checked before committing to a stack.
- **Technologies/concepts:** `python -m venv`, pip, side-by-side Python installs.
- **Actual output & meaning:**
  - Both venvs created; torch 2.15.0+cpu, torch_geometric 2.8.1, networkx 3.7, psycopg2-binary 2.9.13, sqlalchemy 2.1.9 installed.
  - `import torch` and `import torch_geometric` fail in **both** 3.14.5 and 3.11.9 with `OSError: [WinError 4551]` on `torch_python.dll`.
  - Meaning: the block is **OS-level**, not a Python-version problem.
- **Errors & handling:** Same WinError 4551 on both versions. Conclusion: switching Python will not help; a Docker/Linux path or an IT policy exclusion is required.
- **Decisions & alternatives:** Rejected "just use 3.11" as a fix. Kept Docker as candidate (UNVERIFIED) and IT exclusion as alternative.
- **Remember:** Import failures are not always version issues; check OS policy.
- **Interview Q&A:**
  - *How does `python -m venv` work?* Creates an isolated dir with its own interpreter and site-packages.
  - *Why test 3.14 and 3.11?* To tell a version-specific issue apart from an OS-level one.

---

### Task 3 — Dataset Comparison — **DONE**

- **What we did:** Compared IBM AML-Data and IBM AMLSim using GitHub READMEs, Kaggle API data, and an independent DATA_CARD.
- **Why it was necessary:** Select the primary dataset by downloadability, labeling, graph suitability, size, Windows-friendliness.
- **Why at this stage:** Phase 1 needs a dataset; selection precedes download and schema inspection.
- **Technologies/concepts:** Synthetic datasets, AML typologies, CSV, Kaggle API, GitHub, licenses.
- **Actual output & meaning:**
  - IBM AML-Data: direct CSV; full set ~41.6 GB; HI-Small subset ~486 MB; binary `Is Laundering` labels.
  - IBM AMLSim: requires a Java/MASON build with `.sh` scripts — complex on Windows.
  - Decision: **IBM AML-Data (HI-Small)** as primary; AMLSim secondary/optional.
- **Errors & handling:** Box link needs JS/auth; Kaggle API worked without auth for listing.
- **Decisions & alternatives:** Rejected AMLSim as primary (Java build friction). Do not combine datasets.
- **Remember:** Inspect the actual repo — the AML-Data GitHub repo holds only docs; data is on Kaggle/Box.
- **Interview Q&A:**
  - *Why AML-Data over AMLSim?* Direct CSV + pre-labeled; no Java simulator.
  - *What does "synthetic" imply?* Simulated typologies, not real-world detection rates.

---

### Task 4 — IBM AML-Data HI-Small Download — **DONE**

- **What we did:** Ran `scripts/download_aml_data.py` to fetch the three HI-Small files from the Kaggle API into `data/raw/aml_data/` and write `data/SOURCES.md`.
- **Why it was necessary:** Provide real data for schema inspection and later modeling.
- **Why at this stage:** Dataset selected (Task 3); download is the first Phase-1 action.
- **Technologies/concepts:** Kaggle API, `urllib`, chunked download, SHA-256 hashing.
- **Actual output & meaning:**
  - `HI-Small_Trans.csv` — 475,664,283 bytes (453.63 MB)
  - `HI-Small_accounts.csv` — 34,053,187 bytes (32.48 MB)
  - `HI-Small_Patterns.txt` — 323,844 bytes (0.31 MB)
  - The script aborts if the HI-Small total exceeds 1 GB (guard against pulling the 41.6 GB full set).
  - Meaning: only the small subset was downloaded; full dataset intentionally skipped.
- **Errors & handling:** None reported; download completed and `SOURCES.md` written.
- **Decisions & alternatives:** Download via Kaggle API (no auth) rather than Box (JS/auth wall).
- **Remember:** Raw data stays in `data/raw/` (gitignored); never commit it.
- **Interview Q&A:**
  - *Why a size guard in the script?* To avoid accidentally downloading the 41.6 GB full dataset.
  - *Where is provenance recorded?* `data/SOURCES.md` (source URL, license, sizes, SHA-256).

---

### Task 5 — Download Verification & SHA-256 Checksums — **DONE**

- **What we did:** Computed and recorded SHA-256 for each file; documented sizes and license in `data/SOURCES.md`.
- **Why it was necessary:** Prove integrity and reproducibility (detect corruption/tampering; let anyone rebuild from source).
- **Why at this stage:** Immediately after download, before any processing.
- **Technologies/concepts:** SHA-256, file hashing, provenance/lineage.
- **Actual output & meaning (from `data/SOURCES.md` / `docs/dataset_schema.md`):**
  - `HI-Small_Trans.csv` → `b19d39f515523373f991b689c07e11e7b0b95c17a2c27a87d91584ae16c5b040`
  - `HI-Small_accounts.csv` → `786808526e33cfc441212dd6fccda7edfc24172149bed59c6ef59b186836b014`
  - `HI-Small_Patterns.txt` → `2c546b5ce6009e73851f0139af053cf845f08bf92f3bc82fe1eb937dec2ef39b`
  - License: data CDLA-Sharing-1.0; repo code Apache-2.0.
  - Meaning: the exact bytes are pinned; future re-downloads can be verified against these hashes.
- **Errors & handling:** None.
- **Decisions & alternatives:** Store checksums in `SOURCES.md` (committed) while raw files remain gitignored.
- **Remember:** A checksum is only useful if recorded at download time and re-checked later.
- **Interview Q&A:**
  - *Why SHA-256 and not MD5?* SHA-256 is collision-resistant and standard for integrity.
  - *What does a checksum protect against?* Corruption in transit/storage and unintended changes.

---

### Task 6 — Transaction & Account Schema Inspection — **DONE**

- **What we did:** Ran `scripts/inspect_aml_data.py` to read headers, dtypes, nulls, duplicates, label distribution, timestamp range, and unique counts from the actual CSVs; recorded results in `docs/dataset_schema.md`.
- **Why it was necessary:** Establish ground-truth schema (the guide forbids hard-coding column names from memory).
- **Why at this stage:** Right after download; validation rules depend on the real schema.
- **Technologies/concepts:** pandas, dtype inspection, null/duplicate analysis, datetime parsing.
- **Actual output & meaning:**
  - **HI-Small_Trans.csv** — 5,078,345 rows × 11 columns, 0 nulls, 9 duplicate rows, timestamp range 2022-09-01 → 2022-09-18 (18 days).
    Columns (exact): `Timestamp`, `From Bank`, `Account`, `To Bank`, `Account.1`, `Amount Received`, `Receiving Currency`, `Amount Paid`, `Payment Currency`, `Payment Format`, `Is Laundering`.
    Unique: senders 496,995; receivers 420,636; `Amount Paid` 923,873.
  - **HI-Small_accounts.csv** — 518,581 rows × 5 columns, 0 nulls, 0 duplicates.
    Columns (exact): `Bank Name`, `Bank ID`, `Account Number`, `Entity ID`, `Entity Name`.
  - Meaning: raw names use spaces/dots and must be normalized to snake_case; `Timestamp` is a string needing parsing; only binary ground truth exists (no country/KYC/pattern labels).
- **Errors & handling:** None; the 18-day span corrected an earlier third-party claim of "one month."
- **Decisions & alternatives:** Build a schema validator that fails fast on missing columns / wrong types / high nulls / timestamp violations / out-of-set labels.
- **Remember:** Column names are `From Bank`, `Account.1`, `Is Laundering`, etc. — preserve them until normalization.
- **Interview Q&A:**
  - *Why inspect instead of trusting docs?* Docs can be wrong (e.g., date span); the files are ground truth.
  - *What is `Account.1`?* The receiving account column (pandas de-duplicates the second `Account` header).

---

### Task 7 — Label Imbalance & ML Implications — **DONE** (analysis)

- **What we did:** Quantified the class balance and recorded its modeling implications.
- **Why it was necessary:** A 0.102% positive rate dictates model choices and metrics.
- **Why at this stage:** After schema inspection confirmed the label column.
- **Technologies/concepts:** Class imbalance, precision/recall, PR-AUC, `scale_pos_weight`, resampling.
- **Actual output & meaning:**
  - `Is Laundering = 0`: 5,073,168 (99.898%); `= 1`: 5,177 (**0.102%**).
  - Meaning: a naive "always negative" model is 99.898% accurate but catches nothing; accuracy is misleading. Use precision/recall/PR-AUC, class weighting, and time-based splits.
- **Errors & handling:** None.
- **Decisions & alternatives:** Prefer tree models with `scale_pos_weight` and threshold tuning over accuracy; keep LR as an interpretable baseline.
- **Remember:** 0.102% positive — never report accuracy alone.
- **Interview Q&A:**
  - *Why is accuracy misleading here?* The majority class dominates; 99.898% accuracy can mean zero detections.
  - *Name two imbalance mitigations.* Class weighting (`scale_pos_weight`) and resampling/threshold tuning.

---

### Task 8 — Windows Application Control DLL Restrictions — **BLOCKED**

- **What we did:** Attempted to import torch, torch_geometric, and sqlalchemy in both venvs.
- **Why it was necessary:** GraphSAGE and the ORM require these libraries.
- **Why at this stage:** Compatibility testing (Task 2) surfaced the block.
- **Technologies/concepts:** Windows Application Control / AppLocker / WDAC, DLL loading, WinError 4551.
- **Actual output & meaning:**
  - `OSError: [WinError 4551] An Application Control policy has blocked this file` on `torch_python.dll`.
  - `ImportError: DLL load failed while importing _result_cy` for sqlalchemy.
  - Identical on Python 3.14.5 and 3.11.9 → **OS-level**, not version-specific.
  - Meaning: native PyTorch/PyG GraphSAGE **cannot run as-is** on this machine.
- **Errors & handling:** Not fixable in user space; requires an IT policy exclusion, a different machine, or a Linux container (UNVERIFIED, Task 9).
- **Decisions & alternatives:** (1) Request admin exclusion; (2) use Docker/Linux; (3) use a pure-Python graph approach (not in current stack, would need a decision record). No decision finalized.
- **Remember:** This is a policy block, not a code/package bug.
- **Interview Q&A:**
  - *What is AppLocker/WDAC?* Windows mechanisms that restrict which executables/DLLs may run.
  - *Does upgrading Python fix it?* No — 3.11 fails identically.

---

### Task 9 — Docker Feasibility Investigation — **DONE** (verified 2026-12-02)

- **What we did:** Authored `reports/docker_feasibility_report.md` and `scripts/docker_test_ml_stack.py`, then **actually executed** the test inside `python:3.11-slim` and captured the output in `reports/docker_ml_environment_test.md`.
- **Why it was necessary:** Docker (Linux containers via WSL2) could bypass the Windows DLL policy that blocks native PyTorch.
- **Why at this stage:** Native PyTorch is BLOCKED (Task 8); Docker was the leading alternative and needed real proof.
- **Technologies/concepts:** Docker Desktop 4.90.0 (engine 29.7.2), WSL2, Linux containers, read-only bind mount, CPU-only wheels.
- **Actual output & meaning (captured):**
  - Engine: `OSType=linux`, server 29.7.2, mem ≈ 7.648 GiB, 8 CPUs.
  - Image: `python:3.11-slim` (id 7032841967d0, 189 MB).
  - Python 3.11.18; imports OK: numpy 2.4.6, pandas 3.1.2, pyarrow 26.0.1, scikit-learn 1.9.1, networkx 3.6.1, torch 2.15.0+cpu, torch_geometric 2.8.1.
  - NumPy mean 3.0000 / std 1.4142; Pandas shape (3,2), col sum 6.
  - PyTorch 3×3 matmul OK; CUDA available: **False**.
  - GraphSAGE `SAGEConv(8→4)` on 4-node graph → output shape `[4,4]`. `ALL TESTS PASSED`.
  - Meaning: the Windows WinError 4551 DLL block **does not occur** in the Linux container; the minimal CPU ML stack is now **verified**.
- **Errors & handling:** No blocking errors. One non-fatal `FutureWarning: torch.jit.script is deprecated` — ignored, no impact.
- **Decisions & alternatives:** Docker is now the verified path for PyTorch/PyG. Windows venvs remain blocked and untouched. Full-stack within 7.648 GiB still untested.
- **Remember:** The earlier "claimed but unverified" status is resolved — a saved run log now exists in `reports/docker_ml_environment_test.md`.
- **Interview Q&A:**
  - *Why might Docker bypass a Windows DLL policy?* Linux binaries in WSL2 are not subject to Windows user-mode DLL rules — confirmed by this run.
  - *What evidence made it DONE?* A saved `docker run` transcript showing all imports and the GraphSAGE forward pass.

---

### Task 10 — Memory & Resource Strategy (Phase 0) — **DONE** (design only)

- **What we did:** Authored `reports/resource_strategy.md` defining a 16 GB memory budget and execution settings.
- **Why it was necessary:** 16 GB is tight; undisciplined loading would OOM.
- **Why at this stage:** Before any large data processing.
- **Technologies/concepts:** Chunked CSV reading, Parquet, `usecols`, Ollama lifecycle, model sizing.
- **Actual output & meaning:**
  - Never load the full 5.1M-row CSV; use `chunksize` 100k–500k; write validated chunks to Parquet.
  - Keep Ollama stopped during training; small (≤3B) quantized model; GraphSAGE hidden dim 64–128, 2 layers, neighbor sampling; cap RF/XGB `n_estimators`.
  - Meaning: a concrete plan to stay within memory; **no implementation performed**.
- **Errors & handling:** None (design).
- **Decisions & alternatives:** Optional Colab/Kaggle GPU only for repeated-seed GraphSAGE experiments; CPU path must remain reproducible.
- **Remember:** Chunk → Parquet → PostgreSQL; never hold the raw table in memory.
- **Interview Q&A:**
  - *Why chunked reads?* To bound memory on a 16 GB host.
  - *Why stop Ollama during training?* Free RAM for PyTorch CPU training.

---

### Task 11 — Database Strategy (Phase 0) — **DONE** (design only)

- **What we did:** Authored `reports/database_strategy.md` defining the storage split and ingestion flow.
- **Why it was necessary:** Decide what lives in PostgreSQL vs. Parquet and enforce a unidirectional pipeline.
- **Why at this stage:** Before Phase-1 ingestion.
- **Technologies/concepts:** PostgreSQL schema, Parquet snapshots, lineage, leakage control.
- **Actual output & meaning:**
  - Rule: **Raw CSV → Validation → Cleaned Parquet → Feature Engineering → PostgreSQL** (never raw CSV directly into PostgreSQL).
  - PostgreSQL holds serving tables (accounts, transactions, dataset_versions, model_runs, risk_scores, cases, agent_runs, evidence, reports, analyst_actions); Parquet holds snapshots/features/model artifacts (gitignored).
  - Meaning: a reproducibility + audit + memory plan; **no database created**.
- **Errors & handling:** None (design).
- **Decisions & alternatives:** Parquet for columnar reloads; PostgreSQL only for committed, validated rows.
- **Remember:** Only `psycopg2` import succeeded — **PostgreSQL is NOT operational** (no server, daemon was down).
- **Interview Q&A:**
  - *Why not load raw CSV into PostgreSQL?* Validation, memory, and lineage favor a Parquet intermediate.
  - *Is PostgreSQL running?* No — only the psycopg2 driver import was verified.

---

### Task 12 — Phase 1: Dataset Validation & Cleaning Pipeline — **DONE** (verified 2026-12-02)

- **What we did:** Built a chunk-based ingestion + validation + cleaning pipeline (`scripts/aml_pipeline.py`, runner `scripts/run_phase1_pipeline.py`, tests `tests/test_aml_pipeline.py`, deps `scripts/requirements_phase1.txt`) and ran it in the verified Docker `python:3.11-slim` environment. Details in `docs/phase1_pipeline.md`; generated reports in `reports/phase1_validation_report.md` and `data/processed/hi_small_v1/validation_report.json`.
- **Why it was necessary:** Master guide §3.3/§4.1 require fail-fast schema validation, chunked loading for 16 GB, normalized timestamps, and versioned Parquet before any modeling.
- **Why at this stage:** Phase 1 (Data) follows the now-verified environment (Tasks 1–11); clean data is a prerequisite for features/training.
- **Technologies/concepts:** pandas chunked `read_csv`, pyarrow Parquet, SHA-256 content hashing, datetime parsing, label isolation. (See primer §3.4.)
- **Actual output & meaning:**
  - `status: PASS`; transactions **5,078,345**; duplicates **9** (flagged, **kept**); accounts **518,581**.
  - Timestamp range **2022-09-01 00:00:00 → 2022-09-18 16:18:00**; labels `{0: 5,073,168, 1: 5,177}`.
  - Outputs: `transactions_clean.parquet` 220,641,379 B; `labels.parquet` 87,322,718 B; `accounts_clean.parquet` 21,493,977 B.
  - Tests: **9 passed**. Raw files unchanged (SHA-256 match `data/SOURCES.md`).
  - Meaning: a reproducible, memory-bounded clean dataset exists; the label is isolated and cannot leak into serving features.
- **Errors & handling:** (1) `ValueError: cannot insert timestamp, already exists` — the rename already produced `timestamp`; fixed by overwriting the column. (2) One test used the raw `Is Laundering` name instead of normalized `is_laundering`; fixed the test (the pipeline was correct). After fixes: pipeline PASS, 9/9 tests pass.
- **Decisions & alternatives:** Duplicates are **flagged and kept** (not silently dropped) to honor "do not discard data"; `txn_id` includes the row index so identical-content duplicates still get unique, stable keys; accounts loaded whole (small, 32 MB) while transactions are chunked.
- **Remember:** Stable ID = `txn_` + sha256(`row_index|content`)[:16]; label lives only in `labels.parquet`; validation fails fast on missing columns / bad labels / unparseable timestamps / excess nulls.
- **Interview Q&A:**
  - *How do you keep memory bounded on 16 GB?* Chunked reads (500k rows) + Parquet columnar writes; only small aggregates retained.
  - *How do you prevent label leakage at the data layer?* Store `is_laundering` in a separate `labels.parquet` and assert it is absent from `transactions_clean`.
  - *Why flag duplicates instead of dropping them?* To avoid silently discarding data; duplicates remain auditable via `is_duplicate`.

---

### Task 13 — Phase 2: Feature Engineering & Tabular ML — **DONE** (verified 2026-12-02)

- **What we did:** Built a causal feature pipeline (`scripts/features.py`), a chronological quantile split (`scripts/split.py`), and a trainer (`scripts/train_phase2.py`) that fits LR / Random Forest / XGBoost, evaluates on validation & test, and persists artifacts. Ran in Docker image `aml-py2`. Details in `docs/phase2_features.md`.
- **Why it was necessary:** Master guide §4–§6 require leakage-safe features, time-based splits, class-imbalance handling, and a full metric suite before any graph/hybrid work.
- **Why at this stage:** Phase 1 clean data (Task 12) is the prerequisite; tabular baselines must exist before GraphSAGE/hybrid (Phases 4–6).
- **Technologies/concepts:** pandas/pyarrow, scikit-learn (ColumnTransformer, SimpleImputer, OneHotEncoder, StandardScaler), XGBoost, PR-AUC/ROC-AUC, class weighting. (Primer §3.3–§3.6.)
- **Actual output & meaning:**
  - Split (chronological, timestamp-quantile, 1h buffer): train n=3,554,957 pos=2,856; val n=742,065 pos=735; test n=735,211 pos=1,546; buffer excluded 46,112.
  - Test metrics — logreg: F1 0.0248, PR-AUC 0.0111, ROC-AUC 0.9070, FP 71,467; random_forest: F1 0.1899, PR-AUC 0.1120, ROC-AUC 0.9769, FP 1,580; xgboost: F1 0.2651, PR-AUC 0.1769, ROC-AUC 0.9824, FP 2,099.
  - Tests: **11 passed**. Artifacts: `models/phase2_v1/{features.parquet,models.pkl,feature_definitions.json,split_metadata.json}`; reports `reports/phase2_*`.
  - Meaning: XGBoost leads on this synthetic test split (not a real-world claim); imbalance handling and validation-only thresholds applied.
- **Errors & handling:** (1) Initial calendar-span split gave val=224/test=61 due to front-loaded timestamps → switched to a documented timestamp-quantile split. (2) RF memory-thrashed with float64 + 4 jobs → float32 + `max_samples=0.5` + 2 jobs. (3) `SimpleImputer` import path fixed. (4) A rename bug and a test using raw column names were fixed before the full run.
- **Decisions & alternatives:** Strict same-timestamp batch exclusion (no row at T sees another at T); composite account identity `(bank, account)`; currency-aware ratio (NaN on mismatch, median-imputed); account/bank IDs used only for grouping.
- **Remember:** Historical features use only strictly-earlier timestamps; `is_laundering`/`is_duplicate`/IDs never enter features; threshold from validation only.
- **Interview Q&A:**
  - *How is target leakage prevented?* Label stored separately; forbidden-column test; historical features strictly before T; preprocessing fit on train only.
  - *Why quantile split instead of calendar split?* Front-loaded timestamps make a calendar 3-way split leave tiny val/test; quantiles keep splits chronological and populated.
  - *Which metric matters most under 0.1% positives?* PR-AUC (and Precision@K), not accuracy.
  - *Why is XGBoost's result not a real-world claim?* Data is synthetic.

---

### Task 14 — Phase 3: Model Evaluation — **DONE** (verified 2026-12-02)

- **What we did:** Evaluated the saved Phase 2 models (no retraining) on validation-selected thresholds: PR curves, confusion matrices, threshold sensitivity, analyst capacity/precision@K, XGBoost feature importance, class-distribution/temporal-shift analysis, and a model comparison + recommendation. Outputs in `reports/phase3/`; tests in `tests/test_phase3.py`.
- **Why it was necessary:** Master guide §6 requires a full metric suite, leakage-aware evaluation, and analyst-budget metrics before model selection.
- **Why at this stage:** Phase 2 models exist; Phase 3 finalizes evaluation on the untouched test set before graph/hybrid phases.
- **Technologies/concepts:** precision_recall_curve, confusion matrix, precision@K, feature_importances_ (impurity-based), temporal distribution shift. (Primer §3.3, §3.6.)
- **Actual output & meaning (test, validation thresholds):**
  - logreg thr0.955: prec 0.0126, recall 0.592, F1 0.0248, alerts 72,382 (FP 71,467).
  - random_forest thr0.951: prec 0.172, recall 0.212, F1 0.190, alerts 1,908 (FP 1,580).
  - xgboost thr0.981: prec 0.210, recall 0.360, F1 0.265, alerts 2,656 (FP 2,099).
  - Analyst precision@100: RF 0.34, XGB 0.38, logreg 0.0. Precision@1000: XGB 0.275.
  - Top XGB importances: payment_format_ACH 0.32, sender_prior_count 0.052, currency_match 0.038 (importance ≠ causal).
  - Class shift: train pos_rate 0.0008, val 0.0010, test 0.0021 (test has more positives).
  - Tests: **6 passed**.
  - Meaning: XGBoost is the best F1/PR-AUC and best precision@K → recommended for analyst workflow (synthetic-data caveat).
- **Errors & handling:** `precision_recall_curve` was imported inside a function → moved to module level; tests then passed.
- **Decisions & alternatives:** Threshold from validation only (test untouched for selection); RF/XGB compared fairly; feature importance reported as impurity-based, explicitly not causal.
- **Remember:** Do not select thresholds on test; PR-AUC/Precision@K matter under imbalance; feature importance ≠ explanation.
- **Interview Q&A:**
  - *Why choose XGBoost?* Highest test F1/PR-AUC and precision@K; consistent with validation selection.
  - *What is precision@K?* Of the top-K scored alerts, the fraction truly positive — matches analyst review capacity.
  - *Is feature importance causal?* No — impurity-based gain, not a causal effect.

---

### Task 16 — Phase 5: Anomaly Detection — **DONE** (verified 2026-12-02)

- **What we did:** Built unsupervised detectors (IsolationForest, LOF novelty on a 100k sample, robust median/IQR baseline) on Phase 2 features, train-only preprocessing, validation-selected thresholds, evaluated once on test, compared to XGBoost, and ran alert-overlap/complementarity analysis. `scripts/anomaly_phase5.py`, `scripts/train_anomaly_phase5.py`, `tests/test_phase5.py`, `docs/phase5_anomaly_detection.md`, `reports/phase5/`, `models/phase5_v1/`.
- **Why it was necessary:** Master guide §7 needs an anomaly signal (`a_anom`) for the hybrid engine; must be label-free and complementary.
- **Why at this stage:** Tabular (Ph2/3) and graph (Ph4) done; anomaly is the third signal before the hybrid engine (Ph6).
- **Technologies/concepts:** IsolationForest, LocalOutlierFactor (novelty), robust z-score, score-direction normalization, Precision@K. (Primer §3.8.)
- **Actual output & meaning (test):**
  - isolation_forest: F1 0.0050, PR-AUC 0.0023, ROC-AUC 0.557, alerts 228,841.
  - local_outlier_factor: F1 0.0042, ROC-AUC 0.604, alerts 735,097 (bounded 100k sample).
  - robust_zscore: F1 0.0049, ROC-AUC 0.564, alerts 633,635.
  - xgboost baseline: F1 0.265, ROC-AUC 0.982, alerts 2,656.
  - Complementarity: only-anomaly TP=434, union recall 0.641 at 230,747 alerts (statistical, not practical).
  - Tests: **8 passed**. Resource: preprocess ~49s, fit+score ~525s, within 7.6 GiB.
  - Meaning: anomaly detection is near-random here and far worse than XGBoost; some unique positives but at prohibitive alert volume.
- **Errors & handling:** A test expectation for `tp_only_a` was corrected (1, not 0). No pipeline errors.
- **Decisions & alternatives:** LOF bounded to 100k (full infeasible); score direction normalized (higher=more suspicious); threshold from validation only.
- **Remember:** Anomaly scores need direction normalization; unsupervised ≠ better; report alert volume/precision@K.
- **Interview Q&A:**
  - *Why is anomaly detection weak here?* Synthetic, heavily imbalanced; unsupervised scores rank near-random vs supervised XGBoost.
  - *Does overlap prove complementarity?* No — need tp_only_anomaly>0 AND acceptable alert volume.
  - *Why bound LOF?* 3.5M×56 LOF is infeasible in 7.6 GiB; 100k sample documented.

---

### Task 17 — Phase 6: Hybrid Risk Scoring — **DONE** (verified 2026-12-02)

- **What we did:** Regenerated all three transaction-level signals from the SAVED models (no retrain) — Phase 2 XGBoost, Phase 4 GraphSAGE (neighbors recomputed strictly-historically), Phase 5 IsolationForest — aligned by `txn_id`, percentile-normalized (train-referenced), then built and compared hybrid strategies A–E. Weights/thresholds chosen on VALIDATION only; TEST evaluated once. Produced 0–100 risk scores with Low/Medium/High/Critical cuts (50/75/90), deterministic per-transaction explanations (model contributions, not causal), PR/confusion curves, precision@K, risk distribution, and a transaction-level parquet. `scripts/hybrid_risk_phase6.py`, `scripts/evaluate_hybrid_phase6.py`, `tests/test_phase6.py`, `docs/phase6_hybrid_risk.md`, `reports/phase6/`, `models/phase6_v1/`.
- **Why it was necessary:** Master guide §7 needs a single risk engine fusing tabular + graph + anomaly into an explainable score.
- **Why at this stage:** All three signals (Ph2/4/5) exist; hybrid is the fusion step before any agent/API layer.
- **Technologies/concepts:** Percentile/rank normalization, weighted score fusion, validation-only model selection, ablation, Precision@K, score calibration. (Primer §3.9.)
- **Actual output & meaning (test):**
  - A_xgb (champion): F1 0.2651, PR-AUC 0.1769, ROC-AUC 0.9824, prec 0.210, recall 0.360, alerts 2,656.
  - B_xgb_graph, C_xgb_anom, E_weighted3: validation collapsed to xgb=1.0 → identical to A_xgb.
  - D_three_equal: F1 0.1452, ROC-AUC 0.9489, alerts 4,251 (worse).
  - Risk distribution (test): Low 674,018 / Medium 35,347 / High 11,204 / Critical 14,642.
  - Tests: **7 passed**. Runtime ~456s in `aml-py5` (graph+anomaly regen dominant), within 7.6 GiB.
  - Meaning: **the hybrid did NOT beat XGBoost alone** — graph/anomaly added no validation F1, so fusion is not justified here (honest negative result).
- **Errors & handling:** Initial `pr_curves.csv` was 143 MB (all PR points); downsampled to ≤2000 pts/model (script + existing file) → 304 KB. Graph scores aligned by `txn_id` (not row position) to avoid cache/features ordering mismatch.
- **Decisions & alternatives:** Percentile norm referenced to TRAIN (no test leakage); category cuts are policy, not test-tuned; champion selected by validation F1.
- **Remember:** Fusion must earn its complexity on validation; report the negative result; explanations are contributions, not causes.
- **Interview Q&A:**
  - *Did the hybrid help?* No — validation-driven weights collapsed to XGBoost-only; adding graph/anomaly hurt or matched.
  - *How is leakage avoided?* Train-referenced normalization; weights/thresholds from validation; test touched once.
  - *What is the risk score?* 0–100 weighted fusion with fixed category cuts; per-txn contributions explain the score.

---

### Task 18 — Phase 7: PostgreSQL Integration — **DONE** (verified 2026-12-03)

- **What we did:** Stood up a local PostgreSQL 16 (Docker Compose, named volume, healthcheck, env-driven, `.env.example` placeholders), SQLAlchemy 2.0 models + Alembic `0001_initial` migration, a chunked/idempotent ingestion pipeline (`scripts/ingest_phase7.py`), a validation report (`scripts/validate_phase7.py`), and 10 isolated tests (`tests/test_phase7.py`, DB `aml_test`). `db/`, `alembic/`, `docker-compose.yml`, `scripts/Dockerfile.phase7`, `docs/phase7_postgresql.md`, `reports/phase7/`.
- **Why it was necessary:** Master guide §9 needs a persistent relational store for serving/cases/audit; connects Phases 1–6 outputs to a queryable DB.
- **Why at this stage:** All upstream artifacts (Ph1 Parquet, Ph6 scores) exist; DB is the serving layer before any API/agent work.
- **Technologies/concepts:** PostgreSQL 16, Docker Compose, SQLAlchemy 2.0, Alembic, psycopg2 `execute_values` upsert, ON CONFLICT idempotency, chunked Parquet reads, FK integrity. (Primer §3.11.)
- **Actual output & meaning (verified by SQL count(*) + validation):**
  - Row counts source==DB: accounts 518,581; transactions 5,078,345; risk scores 735,211; labels 5,078,345 (inserted==source, skipped 0).
  - Duplicates kept: 9 transactions; 0 dup accounts. Nulls/invalid: 0. Out-of-set categories: 0.
  - Referential integrity: 0 orphans (from/to account, risk, labels).
  - Risk consistency vs Phase 6: 735,211 checked, **0 mismatches**, 0 missing.
  - Tests: **10 passed**. Ingestion ~31 min (5M upserts) within 7.6 GiB.
  - Meaning: a reliable, reproducible, idempotent relational layer now holds all operational data + risk scores; labels isolated.
- **Errors & handling:** (1) `account_id` is 21 chars (`acct_`+16) — widened `String(20)`→`String(21)` in model+migration, recreated schema. (2) Host port 5432 taken by an unrelated container — moved to 5433 via `.env`. (3) A test's raw INSERT omitted NOT NULL `is_duplicate` — fixed the test (production always supplies it). No production data issue.
- **Decisions & alternatives:** Reused documented `make_account_id` (composite identity preserved); labels in a separate table (no leakage into risk/serving); `ON CONFLICT DO NOTHING` for idempotency (vs staging-table swap); host 5433 to avoid conflict.
- **Remember:** Widen ID columns to 21 for `acct_` ids; keep tests on `aml_test`; verify counts with real SQL, never fabricate.
- **Interview Q&A:**
  - *How is ingestion idempotent?* `INSERT ... ON CONFLICT (pk) DO NOTHING` per batch; reruns insert 0.
  - *How are labels kept from leaking?* Operational + risk tables carry no label; labels live in their own table for offline eval only.
  - *Why 5433?* Default 5432 was occupied by another local container; configurable via `.env`.

---

### Task 19 — Phase 8: LangGraph Multi-Agent Investigation — **DONE** (verified 2026-12-03)

- **What we did:** Built a DB-grounded LangGraph workflow investigating one transaction id: 1 controller (Orchestrator) + 6 deterministic workers (Transaction, Risk, Graph, Pattern, Evidence Verification, Report). Provider-independent LLM (deterministic default; optional Ollama) only explains verified evidence and formats the report, with validation + fallback. Read-only worker DB access (`SET TRANSACTION READ ONLY`), controlled persistence into existing `investigations`/`investigation_events` after final state, strict temporal cutoff (`timestamp < target`), no label use. `app/agents/*`, `app/schemas/phase8.py`, `scripts/Dockerfile.phase8`, `requirements_phase8.txt`, `tests/test_phase8.py`, `docs/phase8_agents.md`.
- **Why it was necessary:** Master guide §8 needs a multi-agent, evidence-traceable investigation layer over the Phase 1–7 data.
- **Why at this stage:** All data/ML/DB layers exist; agents are the decision-support layer before any API/UI (Phase 9/10).
- **Technologies/concepts:** LangGraph StateGraph, Pydantic v2 structured state, read-only DB transactions, bounded parameterized SQL, provider-independent LLM with deterministic fallback, prompt-injection defense. (Primer §3.10/3.11.)
- **Actual output & meaning (verified):** End-to-end runs succeed for scored, unscored, and invalid txns. Read-only write blocked; cutoff excludes same-timestamp/future; unscored txn yields has_score=false (no invented score); malformed/unavailable LLM falls back to deterministic; prompt-injection text does not change the decision-support conclusion. Tests: **12 passed** on isolated `aml_test`. Image `aml-py8` (Python 3.11.18; langgraph 0.2.60, langchain-core 0.3.28, pydantic 2.9.2, httpx 0.27.2).
- **Errors & handling:** (1) LangGraph node names collided with state keys -> renamed nodes. (2) `graph.invoke` returns a dict -> re-validated into `InvestigationState`. (3) Test seed needed a flush before FK-dependent labels and a shorter injection string (varchar 32). Fixed in tests only.
- **Decisions & alternatives:** Reused Phase 7 investigation tables (no migration 0002); read-only via `SET TRANSACTION READ ONLY` (no new role); deterministic default LLM (Ollama optional); 7 components per approved design.
- **Remember:** Workers are read-only and deterministic; LLM explains only; cutoff is strict `<`; most txns have no stored score; never claim GraphSAGE inference.
- **Interview Q&A:**
  - *Is this real multi-agent?* Yes — a LangGraph controller routes six distinct DB-grounded workers with a bounded verify/rework loop, not one LLM repeating itself.
  - *How is temporal safety enforced?* Every context query uses `timestamp < target`; same-timestamp and future rows excluded.
  - *What if no LLM?* Deterministic report is produced; Ollama is optional and only formats verified evidence.

---

### Task 20 — Phase 9: FastAPI Backend + React Frontend — **DONE** (verified 2026-12-03)

- **What we did:** Built a full web app around the Phase 8 engine. Backend (FastAPI, image `aml-py9`): bcrypt+JWT auth (access token only), RBAC (analyst/admin), dashboard (real SQL counts + coverage), transaction explorer/detail + risk (verbatim Phase 6 values, explicit unavailable), investigation APIs wrapping `run_investigation` (row-lock duplicate guard, BackgroundTasks, accurate status, notes/events/report). Migration `0002_users` (additive) + idempotent `seed_admin.py`. Frontend (React+Vite+TS, nginx): 8 pages, sidebar, risk badges, loading/empty/error, JWT client. Compose: db (volume preserved) + api + frontend with healthchecks. `app/core|api|services`, `app/schemas/api.py`, `alembic/versions/0002_users.py`, `scripts/{Dockerfile.api,requirements_api.txt,seed_admin.py}`, `frontend/*`, `tests/test_api.py`, `docs/phase9_{backend,frontend,api}.md`.
- **Why it was necessary:** Master guide §9–10 need API + UI for analysts to search, score, investigate, and review reports.
- **Why at this stage:** Data/ML/DB/agents (Ph1–8) exist; API/UI is the presentation layer before hardening (Ph10).
- **Technologies/concepts:** FastAPI, Pydantic v2, JWT (HS256), bcrypt, RBAC, SQLAlchemy read-only sessions, BackgroundTasks, React/Vite/TS, nginx reverse proxy, Docker Compose. (Primer §3.12.)
- **Actual output & meaning (verified):** Backend **9/9 tests** on isolated `aml_test`; frontend **1/1** + `vite build` OK; Compose `up` healthy (db/api/frontend); E2E via nginx proxy: login→dashboard (5,078,345 txns, 14.4774% coverage)→txn risk Low. No Phase 1–8 code/artifacts/DB data changed; prod `aml` untouched by tests.
- **Errors & handling:** (1) `aml_test` already had 0001 tables (Phase 8 create_all) → `alembic stamp 0001` then upgrade. (2) JSONB insert of report datetime → `model_dump(mode="json")`. (3) Frontend build context included node_modules symlinks → `.dockerignore`. (4) Host ports 5432/8000 taken → 5433/8001. (5) Host blocks native `.node` (WDAC) → build/test frontend in Linux container.
- **Decisions & alternatives:** No refresh tokens; no per-user ownership (schema lacks it); BackgroundTasks (no Redis/Celery); migration 0002 for users; new run allowed after completion.
- **Remember:** Workers read-only; labels never exposed; scores verbatim; tests on `aml_test`; native modules need Docker.
- **Interview Q&A:**
  - *How is auth secured?* bcrypt hashes + short-lived HS256 JWT + RBAC; secrets in env.
  - *Does the API reimplement investigations?* No — it calls Phase 8 `run_investigation` in BackgroundTasks and persists status/events.
  - *How are duplicates handled?* Txn-row lock + active-investigation check returns the existing one; new run allowed after completion.

---

## 5. Current Progress Summary

| Area | Status | Notes |
|---|---|---|
| Environment inspection | **DONE** | Win11 build 26100 (product name reports Win10 — confirm), 16 GB, i7-1165G7 |
| Python venvs (.venv 3.14.5, .venv311 3.11.9) | **DONE** | Created; packages installed |
| Dataset comparison | **DONE** | IBM AML-Data HI-Small chosen |
| HI-Small download | **DONE** | 3 files in `data/raw/aml_data/` |
| SHA-256 verification | **DONE** | Recorded in `data/SOURCES.md` |
| Schema inspection | **DONE** | `docs/dataset_schema.md` |
| Label imbalance analysis | **DONE** | 5,177 positives = 0.102% |
| Resource strategy | **DONE (design)** | `reports/resource_strategy.md` |
| Database strategy | **DONE (design)** | `reports/database_strategy.md` |
| torch / torch_geometric / sqlalchemy (native) | **BLOCKED** | WinError 4551 on 3.14.5 and 3.11.9 |
| Docker DLL bypass / ML env | **DONE** | Verified 2026-12-02: `python:3.11-slim` imports torch 2.15.0+cpu + PyG 2.8.1, GraphSAGE forward pass OK (`reports/docker_ml_environment_test.md`) |
| PostgreSQL server | **DONE** | Phase 7: local PG16 via Docker Compose (host 5433); operational `aml` + isolated `aml_test`; 10/10 tests (`docs/phase7_postgresql.md`) |
| PostgreSQL ingestion | **DONE** | Phases 1+6 loaded (accounts 518,581; txns 5,078,345; risk 735,211; labels 5,078,345); idempotent; 0 orphans; risk consistency 0 mismatches (`reports/phase7/`) |
| Schema validator / Parquet pipeline | **DONE** | Phase 1 pipeline PASS; `data/processed/hi_small_v1/*.parquet`; 9/9 tests (`docs/phase1_pipeline.md`) |
| Tabular models (LR/RF/XGB) | **DONE** | Trained & evaluated on time-split; `models/phase2_v1/`, `reports/phase2_*`; 11/11 tests (`docs/phase2_features.md`) |
| Model evaluation (Phase 3) | **DONE** | `reports/phase3/` (PR curves, confusion, threshold sensitivity, precision@K, importance); 6/6 tests; XGBoost recommended |
| Anomaly detection (Phase 5) | **DONE** | `reports/phase5/`, `models/phase5_v1/`; IF/LOF/robust near-random vs XGBoost; 8/8 tests (`docs/phase5_anomaly_detection.md`) |
| GraphSAGE training (Phase 4) | **DONE** | `reports/phase4/`, `models/phase4_v1/`; transaction-edge classifier, validation threshold |
| Hybrid risk scoring (Phase 6) | **DONE** | `reports/phase6/`, `models/phase6_v1/`; A–E ablation, champion XGBoost-only (fusion did not beat it); 7/7 tests (`docs/phase6_hybrid_risk.md`) |
| LangGraph agents + Ollama | **DONE (agents; LLM optional)** | Phase 8: 7-component LangGraph investigation, deterministic default, optional Ollama; read-only + audited; 12/12 tests (`docs/phase8_agents.md`). Ollama not installed (optional). |
| FastAPI service | **DONE** | Phase 9: JWT+RBAC, dashboard, transactions/risk, investigations (wraps Phase 8); 9/9 tests (`docs/phase9_backend.md`) |
| React/TypeScript dashboard | **DONE** | Phase 9: 8 pages, Vite/TS, nginx; 1/1 test + build (`docs/phase9_frontend.md`) |
| Docker Compose full stack | **DONE (local)** | Phase 9: db+api+frontend, healthchecks, volume preserved; 7.648 GiB cap noted |
| Final integration & hardening | **DONE** | Phase 10: full audit, E2E workflows A–E, security/perf/deployment audits, frontend healthcheck fix; 39/39 tests (`reports/phase10/`, `docs/phase10_hardening.md`) |

**Phases 1–10 are complete: tabular (LR/RF/XGB), GraphSAGE, anomaly, hybrid risk engine, a local PostgreSQL data layer, a LangGraph multi-agent investigation workflow, a full FastAPI + React web app (JWT/RBAC, dashboard, explorer, investigations), and final integration/hardening/deployment validation. No real-world accuracy is claimed (synthetic data). The hybrid did not outperform XGBoost alone.**

### Task 21 — Phase 10: Final Integration, Hardening, Testing & Deployment — **DONE** (verified 2026-12-03)
- **Audit (Stage 1):** Ran actual suites — API+Phase8 22, Phase7 10, Phase6 7 (39 total). DB counts intact (accounts 518,581; txns 5,078,345; risk 735,211; labels 5,078,345; users; alembic `0002_users`). Confirmed **no `labels` reference in operational code**; `.env` gitignored; no secrets tracked.
- **Integration (Stage 2):** Live-stack E2E — A (login→dashboard→search→detail→risk), B (investigation→completed, 3 events, report), C (unscored txn: no artificial score, limitation noted), D (invalid 401, analyst→admin 403, admin OK, missing/invalid token 401), E (restart api+frontend, 5 investigations/15 events persisted, migrations consistent). See `reports/phase10/integration_test_results.md`.
- **Security (Stage 3):** Code/config review — no Critical/High; Medium items (least-privilege DB role, httpOnly token, port binding) documented as optional. `reports/phase10/security_audit.md`. No certification claimed.
- **Performance (Stage 4):** Measured — dashboard 318ms, search 192ms, detail 20ms, investigation 66ms; no full loads; bundle ~177kB. `reports/phase10/performance_audit.md`.
- **Deployment (Stage 5):** Compose validated; **fixed frontend healthcheck** (`localhost`→`127.0.0.1`, IPv6 mismatch); all services healthy. `reports/phase10/deployment_readiness.md`, `docs/phase10_hardening.md`, `README.md`.

---

## 6. Next Steps (in order)

1. **PyTorch blocker resolved via Docker (DONE).** The verified `python:3.11-slim` path (`reports/docker_ml_environment_test.md`) is the execution environment for PyTorch/PyG. Native Windows venvs remain blocked and untouched.
2. **PostgreSQL (DONE).** Phase 7: local PG16 via Docker Compose (host 5433), schema + migrations, idempotent ingestion of Ph1+Ph6, validation PASS, 10/10 tests (`docs/phase7_postgresql.md`, `reports/phase7/`).
3. **Schema validator + chunked CSV → Parquet pipeline (DONE).** Outputs in `data/processed/hi_small_v1/`; proceed to feature engineering next.
4. **Feature engineering (DONE)** + **tabular baselines (DONE)** — causal features and LR/RF/XGB trained & evaluated (`docs/phase2_features.md`, `reports/phase2_*`).
5. **Model evaluation (DONE)** — Phase 3 metrics, curves, threshold sensitivity, precision@K, recommendation: XGBoost (`reports/phase3/`).
6. **Anomaly detection (DONE)** — Phase 5 IF/LOF/robust; near-random vs XGBoost (`reports/phase5/`).
7. **Hybrid risk engine (DONE)** — Phase 6 A–E ablation; champion XGBoost-only (`reports/phase6/`).
8. **Graph construction + GraphSAGE** (Phases 4–5) already done; revisit only if hybrid needs it.
9. **Agent layer (DONE, Phase 8)** — LangGraph multi-agent investigation (deterministic default, optional Ollama). **Next:** FastAPI service, React dashboard, full Docker Compose app stack (Phases 9–10).

---

## 7. Consolidated Interview Questions & Answers

- **Why is the dataset synthetic, and does that matter?** It is simulation-generated (no real customer data, safe to share, known labels), but results describe simulated typologies and cannot establish real-world banking performance.
- **What is the positive rate and why does it matter?** 5,177 / 5,078,345 ≈ 0.102%; accuracy is misleading, so use precision/recall/PR-AUC and imbalance handling.
- **Why Parquet before PostgreSQL?** Columnar compression, selective column reads, validation gate, lineage, and memory safety on 16 GB.
- **What is data leakage and how is it prevented?** Future/test info leaking into training; prevented by training-only fitting and time-based splits with a gap.
- **What does WinError 4551 mean, and does Python 3.11 fix it?** An Application Control policy blocked a DLL; no, 3.11 fails identically — it is OS-level.
- **Did Docker solve the DLL block?** Not proven — the report claims it, but no saved execution log exists; treat as UNVERIFIED.
- **Is PostgreSQL operational?** No — only `psycopg2` import succeeded; no server/connection was tested.
- **How does GraphSAGE differ from tabular models?** It uses message passing over the account graph to capture network structure, requiring PyTorch/PyG.
- **What is hybrid risk scoring?** A calibrated, weighted combination of tabular + graph + anomaly scores with a per-component explanation.
- **What is the role of LangGraph and Ollama?** Orchestrate specialized agents as a stateful workflow, using a local LLM for zero-budget operation.

---

## 8. Glossary

- **AML:** Anti-Money Laundering — rules/systems to detect and prevent disguising illegal funds.
- **Transaction monitoring:** Watching money flows to flag suspicious patterns.
- **Synthetic dataset:** Computer-generated data with known labels (not real people).
- **Class imbalance:** One class is far rarer (here positives ≈ 0.102%).
- **Precision / Recall / PR-AUC:** Metrics that matter under heavy imbalance (accuracy does not).
- **Data validation:** Checking schema/types/ranges/labels before use; fail fast.
- **Parquet:** Compressed columnar file format for memory-efficient reads.
- **Feature engineering:** Building model inputs from raw columns.
- **Data leakage:** Future/test information contaminating training.
- **Logistic Regression:** Simple, interpretable linear classifier.
- **Random Forest:** Ensemble of decision trees.
- **XGBoost:** Gradient-boosted trees; `scale_pos_weight` aids imbalance.
- **Graph / Node / Edge:** Accounts (nodes) linked by transactions (edges).
- **GraphSAGE:** GNN that learns node embeddings via neighbor aggregation.
- **Message passing:** Repeated neighbor-information aggregation in a GNN.
- **Anomaly detection:** Finding unusual items without labels.
- **Isolation Forest:** Tree-based anomaly detector; anomalies isolate faster.
- **Hybrid risk score:** Combined, explainable score from multiple signals.
- **Calibration (isotonic/Platt):** Aligning scores to probabilities.
- **Multi-agent system:** Multiple specialized agents collaborating.
- **LangGraph:** Library to orchestrate agent workflows as a stateful graph.
- **Ollama:** Tool to run local LLMs (zero-budget).
- **FastAPI:** Python REST API framework with Pydantic validation.
- **PostgreSQL:** Relational ACID database.
- **React + TypeScript:** Component UI framework with static typing.
- **Docker / Docker Compose:** Container runtime / multi-container orchestration.
- **WSL2:** Microsoft's real Linux kernel enabling Linux containers on Windows.
- **WinError 4551:** Windows Application Control blocked a file/DLL.
- **SHA-256:** Cryptographic checksum for integrity verification.
- **Chunking:** Reading a large file in bounded pieces to cap memory.
- **Parquet (columnar):** Compressed store allowing selective column reads.
- **Stable ID:** Deterministic hash-based key reproducible across runs.
- **Label isolation:** Keeping the target in a separate table so it cannot enter serving features.
- **Fail-fast validation:** Aborting ingestion on the first schema/quality violation.
- **Strict historical feature:** Value computed only from transactions with timestamp strictly earlier than the current one (same-timestamp rows excluded).
- **Quantile split:** Chronological cut at time quantiles (not random) so each split is populated.
- **Class weighting (`class_weight`):** Increase the loss weight of the rare positive class.
- **`scale_pos_weight`:** XGBoost's positive-class weight = negatives/positives.
- **Imputation (median):** Replacing NaN (e.g., mismatched-currency ratio) with a train-fitted statistic.
- **One-hot encoding:** Turning a categorical column into binary indicator columns.
- **PR-AUC:** Area under the precision-recall curve; primary metric under heavy imbalance.
- **ROC-AUC:** Area under the ROC curve; ranking quality across thresholds.
- **Precision@K:** Fraction of true positives among the top-K highest-scored alerts (analyst capacity).
- **Threshold sensitivity:** How precision/recall/F1/alerts change as the decision threshold varies.
- **Feature importance (impurity):** Model-derived gain ranking; NOT a causal explanation.
- **Distribution shift:** Change in class/positivity rate across time-ordered splits.
- **Anomaly score direction:** Oriented so higher = more suspicious (sklearn decision negated).
- **Isolation Forest:** Tree ensemble that isolates anomalies (shorter paths = more anomalous).
- **Local Outlier Factor (novelty):** Density-based outlier score; novelty mode scores new data.
- **Robust z-score:** Median/IQR-based anomaly magnitude (outlier-resistant).
- **Complementarity:** Whether one model catches true positives another misses (needs tp_only>0 and feasible volume).