# Memory & Resource Strategy Report — Phase 0 Assessment (Task 4)

**Project:** AML Transaction Investigator
**Assessment date:** 2026-12-02
**Assessor:** Cline
**Status:** Assessment complete — design only, no implementation

---

## 1. Memory budget

| Item | Budget | Source |
|---|---|---|
| Total system RAM | 16 GB (2 × 8 GB DDR4-3200) | Observed |
| Full stack (all services) | < 10 GB resident | Guide Section 2.3 |
| LLM (Ollama) | < 4 GB resident | Guide Section 2.3 |
| CPU-first; GPU optional, not required for tests | — | Guide Section 2.3 |

16 GB is exactly at the constraint — tight but workable with disciplined memory management.

---

## 2. Execution settings for 16 GB RAM

### 2.1 Chunked CSV processing
- **Never** `pd.read_csv()` the full 5.1M-row AML-Data file at once.
- Use `pd.read_csv(..., chunksize=N)` (e.g., 100k–500k rows per chunk) for ingestion, validation, and feature passes.
- Write each validated chunk to cleaned Parquet incrementally; do not hold the full raw table in memory.
- Parquet is already supported (pyarrow 24.0.0 installed globally).

### 2.2 Avoid loading unnecessary datasets
- Load only the columns needed for the current stage (use `usecols`).
- Keep raw CSV outside the repo; work from cleaned Parquet snapshots.
- Do not load both AML-Data and AMLSim simultaneously (guide: do not combine datasets).

### 2.3 Ollama lifecycle
- **Keep Ollama stopped during GraphSAGE training.** The LLM is not needed for training and its resident memory (~2–4 GB for a small model) would compete with PyTorch CPU training.
- Start Ollama only during agent-workflow phases (Phase 7+) and stop it before ML training.

### 2.4 Model sizes for local inference
- Ollama: use a small open-weight model (e.g., 1B–3B parameter dense model, quantized) targeting < 4 GB resident. Do not use large 70B-class models.
- GraphSAGE: 2-layer mean aggregation with neighbor sampling; keep hidden dimension modest (e.g., 64–128) to fit CPU/16 GB.
- Tabular models (LR, RF, XGBoost): in-memory, modest; XGBoost `scale_pos_weight` and tree count bounded.

### 2.5 Tasks suited to free Colab/Kaggle GPU (optional, experiments only)
- GraphSAGE training over repeated seeds (Phase 5) — optional GPU acceleration; results must be reproducible on CPU per guide.
- Hyperparameter searches with larger search budgets.
- **Rule:** any GPU experiment must be reproducible on CPU; no cloud dependency in production path (guide Section 15).

---

## 3. Memory-risk tasks and mitigations

| Task | Risk | Mitigation |
|---|---|---|
| Full 5.1M-row raw CSV load | High (OOM) | Chunked reading; column subsetting; Parquet snapshots |
| NetworkX graph over all 5.1M edges | High | Build graph per time window; training-period edges only |
| PyG full-batch conversion | High | Mini-batch neighbor sampling; no full-graph load |
| Ollama running during training | Medium | Stop Ollama before training; start only for agent phase |
| XGBoost large tree ensemble | Medium | Limit `n_estimators`, `max_depth`, `subsample` |

---

## 4. Recommended tool / library sizes

| Component | Recommended setting | Rationale |
|---|---|---|
| Pandas chunksize | 100k–500k rows | Fits in memory; good I/O tradeoff |
| Ollama model | ≤ 3B params, quantized | < 4 GB resident |
| GraphSAGE hidden dim | 64–128 | CPU/16 GB friendly |
| GraphSAGE layers | 2 | Per guide Section 5.3 |
| Neighbor sampling | Fixed fanout per layer | Bounded mini-batch memory |
| Tabular `n_estimators` (RF/XGB) | ≤ 300–500 | Bounded memory/training time |

---

## 5. Summary

- 16 GB RAM is sufficient if the pipeline uses chunked CSV → Parquet → PostgreSQL, never loads raw full tables, keeps Ollama stopped during training, and uses small local models.
- Optional Colab/Kaggle GPU only for GraphSAGE repeated-seed experiments; CPU path must remain the default and tested path.
- No implementation performed; this is a design for Phase 0/1 execution.
