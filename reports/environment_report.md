# Environment Report — Phase 0 Assessment (Task 1)

**Project:** AML Transaction Investigator
**Assessment date:** 2026-12-02
**Assessor:** Cline (Senior ML / Dev Environment Engineer)
**Status:** Assessment complete — isolated venv created and tested; Windows Application Control DLL blocker identified for torch/sqlalchemy; awaiting dataset download approval

---

## 1. Operating system

| Property | Observed value | Guide requirement | Verdict |
|---|---|---|---|
| Product name | Windows 10 Home Single Language | Windows 11 | ⚠️ Discrepancy — see below |
| Build | 10.0.26100.1 | Windows 11 | Build 26100.1 is Windows 11 24H2 kernel; product name reports "Windows 10 Home". Confirm actual edition before Phase 1. |
| Architecture | 64-bit (AMD64) | 64-bit | ✓ |

Note: `Get-ComputerInfo` reports `WindowsProductName = Windows 10 Home Single Language` but `OsHardwareAbstractionLayer = 10.0.26100.1`, which is the Windows 11 24H2 build. This is likely an edition-string reporting quirk, but it should be confirmed before relying on "Windows 11" behavior (WSL2, Hyper-V, Docker Desktop feature set).

---

## 2. Hardware

| Property | Observed value | Guide constraint | Verdict |
|---|---|---|---|
| Total physical memory | 16 GB (2 × 8 GB DDR4-3200) | 16 GB | ✓ Matches |
| CPU | Intel Core i7-1165G7 @ 2.80 GHz | — | 4 cores / 8 logical processors |
| GPU | Not queried (no NVIDIA tools present) | CPU-first; GPU optional | No GPU assumed; CPU-only path must work |

Memory is exactly at the 16 GB budget — tight but workable with chunked processing and CPU-first model settings (see `reports/resource_strategy.md`).

---

## 3. Toolchain availability

| Tool | Observed version | Guide requirement | Verdict |
|---|---|---|---|
| Git | 2.54.0.windows.1 | Git | ✓ Available |
| Docker | 29.7.2 (client); daemon **NOT running** | Docker Desktop | ⚠️ Client installed, daemon not started |
| Python (system) | 3.14.5 | Python 3.11 | ⚠️ Mismatch — see below |
| Python executable | `C:\Users\shwet\AppData\Local\Python\pythoncore-3.14-64\python.exe` | — | User-local install |

### Python version discrepancy (important)
The master guide mandates **Python 3.11**. The machine has **Python 3.14.5** (user-local, May 2026 build). Python 3.14 is very new; some third-party wheels may not yet be available for cp314 on Windows. PyTorch/PyG claim 3.14 support (see compatibility report), but this should be verified by an actual install test before Phase 1.

**Recommendation:** Do not modify the existing global Python installation (per project rule). Create an isolated virtual environment for the project. If cp314 wheels are missing for a required package, install Python 3.11 side-by-side (python.org installer) and point the project venv at it, aligning with the guide.

## 4. Installed Python libraries (global Python 3.14)

Observed via `python -m pip list` in the system Python 3.14 environment.

### Present and usable

| Library | Version | Role in project |
|---|---|---|
| pandas | 3.0.3 | Data processing |
| numpy | 2.4.6 | Numerical computing |
| scikit-learn | 1.9.0 | Classical ML baselines |
| xgboost | 3.2.0 | Tabular boosting baseline |
| fastapi | 0.142.2 | API layer |
| uvicorn | 0.49.0 | ASGI server |
| pydantic | 2.13.5 | Request/response schemas |
| psycopg2-binary | 2.9.12 | PostgreSQL adapter |
| pyarrow | 24.0.0 | Parquet read/write |
| pytest | 8.4.2 | Unit/integration tests |
| pytest-cov | 6.3.0 | Coverage |
| httpx | 0.28.1 | API test client |
| python-dotenv | 1.2.2 | `.env` secrets |
| scipy | 1.17.1 | Scientific computing |
| SQLAlchemy | 2.1.3 | ORM (see runtime issue below) |
| streamlit | 1.58.0 | (not in stack; present) |
| jupyter / ipython / notebook | various | (not in stack; present) |

### Missing / not installed in venv (as of testing)

| Library | Role | Notes |
|---|---|---|
| langgraph | Agent workflow | Not yet installed |
| ollama (python client) | LLM client | Not yet installed |
| alembic | DB migrations | Not yet installed |

### Actual venv test results (Python 3.14.5, `.venv`)

These were executed by installing packages in the isolated venv and attempting imports — NOT web research.

| Package | Version | Install | Import | Detail |
|---|---|---|---|---|
| torch | 2.15.0+cpu | ✅ | ❌ **BLOCKED** | `OSError: [WinError 4551] Application Control policy blocked torch_python.dll` |
| torchvision | 0.29.2+cpu | ✅ | Not tested | Depends on torch |
| torchaudio | 2.11.1+cpu | ✅ | Not tested | Depends on torch |
| torch_geometric | 2.8.1 | ✅ | ❌ **BLOCKED** | `import torch_geometric` → `import torch` → same WinError 4551 |
| networkx | 3.7 | ✅ | ✅ OK | Graph construction available |
| psycopg2-binary | 2.9.13 | ✅ | ✅ OK | PostgreSQL driver works |
| sqlalchemy | 2.1.9 | ✅ | ❌ **BLOCKED** | `ImportError: DLL load failed while importing _result_cy` (same WinError 4551 policy) |

### Python 3.11 side-by-side test (`.venv311`, Python 3.11.9)

| Test | Result |
|---|---|
| 3.11 venv creation | ✅ Succeeded |
| torch CPU install in 3.11 venv | ✅ Installed |
| `import torch` in 3.11 venv | ❌ **Same WinError 4551** on `torch_python.dll` |

**Conclusion:** The DLL block is **OS-level (Windows Application Control / AppLocker / WDAC)**, not a Python 3.14 compatibility issue. Python 3.11 fails identically. Switching Python versions will not fix it.

### PostgreSQL

- `psycopg2-binary` imports OK in venv (verified above).
- No PostgreSQL server/client CLI tools (`psql`, `pg_isready`, `postgres`) found on PATH.
- Docker daemon not running, so no PostgreSQL container available for connection testing.
- A PostgreSQL connection test could not be performed.


## 5. Missing system tools

- `ollama` binary: **not found** on PATH (`where ollama` returned empty). Ollama desktop must be installed separately if the LLM agent layer is used. Zero-budget: Ollama is free and local.
- `head` (Unix): not available in PowerShell; use `Select-Object -First` or `Get-Content` instead.
- `wmic`: deprecated/not available on this Windows build; use `Get-CimInstance` / PowerShell instead.

## 6. Dependency gaps to resolve before Phase 1

| Item | Status | Approval needed? |
|---|---|---|
| Isolated venv (`.venv`, Python 3.14.5) | ✅ Created | No |
| Side-by-side venv (`.venv311`, Python 3.11.9) | ✅ Created | No |
| torch (CPU) | Installed but **cannot import** (WinError 4551 OS policy) | N/A — blocked by OS policy |
| torch_geometric | Installed but **cannot import** (depends on torch) | N/A — blocked by OS policy |
| networkx | ✅ Installed and importable | No |
| psycopg2-binary | ✅ Installed and importable | No |
| sqlalchemy | Installed but **cannot import** (WinError 4551 OS policy) | N/A — blocked by OS policy |
| langgraph | Not yet installed | Yes — major dependency |
| ollama desktop + python client | Not yet installed | Yes — optional runtime |
| alembic | Not yet installed | No — code-level decision |
| DLL block unblock (torch/sqlalchemy) | Requires Windows admin to add venv exclusion to Application Control policy | Yes — IT policy change |

No global Python installation was modified. All packages installed in isolated venvs only.

## 7. Summary

- Hardware meets the 16 GB / CPU-first constraint (16 GB RAM, i7-1165G7 4c/8t).
- Git available. Docker client installed but daemon **not running**.
- Core data/ML libs present in global Python 3.14: pandas, numpy, sklearn, xgboost, fastapi, pyarrow, pytest.
- Isolated venv created at `.venv` (Python 3.14.5) and `.venv311` (Python 3.11.9).
- **Critical blocker:** Windows Application Control policy blocks `torch_python.dll` and sqlalchemy's `_result_cy` on this machine. Confirmed on both Python 3.14.5 and 3.11.9. **CPU-based GraphSAGE/PyTorch cannot run locally as-is.** Requires IT policy exclusion or alternative approach.
- psycopg2-binary and networkx work fine in venv.
- No PostgreSQL server available for connection testing (Docker daemon not running, no psql CLI).
- No datasets downloaded. No models trained. No application features built.
