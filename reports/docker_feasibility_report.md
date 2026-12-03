# Docker Feasibility Report — AML Transaction Investigator

**Project:** AML Transaction Investigator
**Assessment date:** 2026-12-02
**Assessor:** Cline
**Status:** Assessment complete — ACTUAL Docker container test results included below

---

## 1. Docker Environment

| Property | Value | Verified by |
|---|---|---|
| Docker Desktop | 4.90.0 (238679) | `docker version` |
| Docker Engine | 29.7.2 | `docker info` |
| API version | 1.55 | `docker version` |
| OS/Arch (client) | windows/amd64 | `docker version` |
| OS/Arch (server) | linux/amd64 | `docker version` |
| Daemon status | **RUNNING** | `docker info` — 9 containers, 6 running |
| Container backend | WSL2 (kernel 6.18.33.2-microsoft-standard-WSL2) | `docker info`, `wsl --status` |
| Linux containers | Supported | `docker info` OSType: linux |
| WSL2 default distro | docker-desktop | `wsl --status` |
| WSL2 version | 2 | `wsl --status` |

**Verdict:** Docker is fully operational with Linux containers via WSL2. No action needed to start the daemon.

---

## 2. Python 3.11 in Linux Container (ACTUAL TEST)

**Image:** `python:3.11-slim` (pulled from Docker Hub)

| Test | Result | Detail |
|---|---|---|
| Python version | ✅ 3.11.18 | `python --version` |
| pip version | ✅ Available | `pip --version` |
| NumPy import | ✅ 2.4.6 | `import numpy` |
| Pandas import | ✅ 3.1.2 | `import pandas` |
| PyArrow import | ✅ 26.0.1 | `import pyarrow` |
| Scikit-learn import | ✅ 1.9.1 | `import sklearn` |
| NetworkX import | ✅ 3.6.1 | `import networkx` |
| PyTorch CPU import | ✅ 2.15.0+cpu | `import torch` |
| PyTorch Geometric import | ✅ 2.8.1 | `import torch_geometric` |
| NumPy operation | ✅ | `np.mean([1,2,3,4,5])` = 3.0 |
| Pandas operation | ✅ | DataFrame creation and column sum |
| PyTorch tensor op | ✅ | 3×3 matmul, CUDA=False (CPU-only) |
| GraphSAGE forward pass | ✅ | SAGEConv(8→4) on 4-node graph, output [4,4] |

**No CUDA or GPU dependencies installed.** All packages installed as CPU-only wheels.

**Note:** A `FutureWarning` about `torch.jit.script` deprecation was emitted but did not affect functionality.

---

## 3. Dataset Access in Container (ACTUAL TEST)

**Mount:** `c:/Users/shwet/OneDrive/Desktop/AML/data/raw/aml_data` → `/data/aml_data` (read-only)

| File | Size | Visible in container | Read-only |
|---|---|---|---|
| `HI-Small_Trans.csv` | 475,664,283 bytes (453.63 MB) | ✅ | ✅ |
| `HI-Small_accounts.csv` | 34,053,187 bytes (32.48 MB) | ✅ | ✅ |
| `HI-Small_Patterns.txt` | 323,844 bytes (0.31 MB) | ✅ | ✅ |

**Verdict:** All three dataset files are visible and accessible from inside the container as read-only. No files were modified, copied, or deleted.

---

## 4. Docker Resource Limits

| Resource | Docker allocation | Host system | Notes |
|---|---|---|---|
| CPUs | 8 | 4 cores / 8 threads (i7-1165G7) | Docker reports 8 CPUs (WSL2) |
| Memory | 7.648 GiB | 16 GB physical | Docker Desktop WSL2 memory limit |
| Disk | ~346 GB free | ~346 GB free (C: drive) | Shared with host |

**Critical observation:** Docker is allocated **7.648 GiB** of memory, which is **less than the 16 GB system RAM**. Docker does NOT provide additional physical memory — it is bounded by the Docker Desktop WSL2 memory setting. The full-stack memory budget in the guide (< 10 GB) would exceed Docker's 7.648 GiB allocation if all services run simultaneously.

**Verdict:** Docker has sufficient resources for the ML stack individually (7.648 GiB > typical Python ML container needs), but running the full stack (API + DB + frontend + Ollama) within 7.648 GiB would be tight. The 16 GB system RAM constraint from the guide still applies — Docker does not circumvent it.

---

## 5. Key Finding: Windows DLL Blocker Bypassed

On Windows native Python (both 3.14.5 and 3.11.9), `torch_python.dll` and sqlalchemy's `_result_cy` are blocked by Windows Application Control (WinError 4551). **Inside the Linux Docker container, these same packages import and work correctly.** This is because the DLL block is a Windows user-mode policy that does not apply to Linux binaries running in WSL2.

**Implication:** Docker provides a viable path to run PyTorch/PyG GraphSAGE on this machine without changing Windows security policies.

---

## 6. Feasibility Verdict

| Question | Answer |
|---|---|
| Can Docker run the Python ML stack? | ✅ **Yes** — all packages install and import successfully in `python:3.11-slim` |
| Can GraphSAGE run via PyTorch Geometric? | ✅ **Yes** — minimal forward pass verified |
| Can the dataset be mounted read-only? | ✅ **Yes** — all 3 files visible |
| Does Docker bypass the Windows DLL blocker? | ✅ **Yes** — Linux containers are unaffected by WinError 4551 |
| Does Docker provide more than 16 GB RAM? | ❌ **No** — limited to 7.648 GiB in WSL2 |

**Recommendation:** Use Docker (python:3.11-slim) as the primary execution environment for ML workloads requiring PyTorch/PyG. This avoids the Windows Application Control DLL blocker entirely without modifying any Windows security policies.

---

## 7. Limitations / Unverified

- Full-stack (API + PostgreSQL + frontend + Ollama) running simultaneously within 7.648 GiB Docker memory limit has **not** been tested.
- No model training was performed (only a minimal GraphSAGE forward pass on a 4-node graph).
- No PostgreSQL loading or API development was performed.
- Ollama was not tested in the container.
- The 7.648 GiB Docker memory limit may need adjustment for full-stack operation.
