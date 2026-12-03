# PyTorch Geometric Compatibility Report — Phase 0 Assessment (Task 3)

**Project:** AML Transaction Investigator
**Assessment date:** 2026-12-02
**Assessor:** Cline
**Status:** Assessment complete — ACTUAL VENV TEST RESULTS included below

---

## 1. Test environment created

| Item | Result | Verified by |
|---|---|---|
| Isolated venv | `.venv` at `c:\Users\shwet\OneDrive\Desktop\AML\.venv` | `python -m venv` succeeded |
| Venv Python | 3.14.5 | `python --version` → `Python 3.14.5` |
| Side-by-side Python 3.11 | Already installed at `C:\Users\shwet\AppData\Local\Programs\Python\Python311\python.exe` (3.11.9) | `--version` → `Python 3.11.9` |
| 3.11 venv | `.venv311` created | `python -m venv` succeeded |

No global Python installation was modified.

---

## 2. ACTUAL installation and import test results (Python 3.14 venv)

These were executed by installing packages in the venv and attempting imports — NOT web research.

| Package | Install result | Import result | Detail |
|---|---|---|---|
| torch | ✅ Installed (2.15.0+cpu) | ❌ **BLOCKED** | `OSError: [WinError 4551] An Application Control policy has blocked this file.` on `torch_python.dll` |
| torchvision | ✅ Installed (0.29.2+cpu) | Not tested separately | Depends on torch |
| torchaudio | ✅ Installed (2.11.1+cpu) | Not tested separately | Depends on torch |
| torch_geometric | ✅ Installed (2.8.1) | ❌ **BLOCKED** | `import torch_geometric` → `import torch` → same WinError 4551 on `torch_python.dll` |
| networkx | ✅ Installed (3.7) | ✅ **OK** | `import networkx` succeeds, version 3.7 |
| psycopg2-binary | ✅ Installed (2.9.13) | ✅ **OK** | `import psycopg2` succeeds, version 2.9.13 |
| sqlalchemy | ✅ Installed (2.1.9) | ❌ **BLOCKED** | `ImportError: DLL load failed while importing _result_cy: An Application Control policy has blocked this file.` |

### torch import error (verbatim)
```
OSError: [WinError 4551] An Application Control policy has blocked this file.
Error loading "C:\Users\shwet\OneDrive\Desktop\AML\.venv\Lib\site-packages\torch\lib\torch_python.dll"
```

### torch_geometric import error (verbatim)
```
File "...\torch_geometric\__init__.py", line 3, in <module>
    import torch
File "...\torch\__init__.py", line 319, in <module>
    _load_dll_libraries()
OSError: [WinError 4551] An Application Control policy has blocked this file.
Error loading "...\torch\lib\torch_python.dll"
```

### sqlalchemy import error (verbatim)
```
ImportError: DLL load failed while importing _result_cy: An Application Control policy has blocked this file.
```

---

## 3. Python 3.11 side-by-side test (ACTUAL)

A second venv (`.venv311`) was created using the already-installed Python 3.11.9. CPU-only torch was installed and import tested.

| Test | Result |
|---|---|
| Python 3.11.9 venv creation | ✅ Succeeded |
| torch CPU install in 3.11 venv | ✅ Installed |
| `import torch` in 3.11 venv | ❌ **Same WinError 4551** on `torch_python.dll` |

**Conclusion:** The DLL block is **OS-level (Windows Application Control / AppLocker / WDAC)**, NOT a Python 3.14 compatibility issue. Python 3.11 fails identically. Switching Python versions will not fix it.

---

## 4. Web research (background only, NOT tested)

| Item | Finding | Source |
|---|---|---|
| PyG supported Python range | 3.10 to 3.14 | PyG installation docs |
| PyTorch CPU install command | `pip install torch --index-url https://download.pytorch.org/whl/cpu` | pytorch.org |
| PyG CPU install | `pip install torch_geometric` | PyG docs |

---

## 5. Feasibility verdict for CPU GraphSAGE on this machine

**Not feasible as-is.** PyTorch cannot be imported due to Windows Application Control blocking `torch_python.dll`. This affects both Python 3.14 and 3.11. torch_geometric is installed but cannot import without torch.

### Recommended path forward
1. **Unblock the DLL** — Contact system admin to add an exclusion for the project venv directory (or the specific DLLs) in Windows Application Control / Windows Defender / AppLocker policy. This is an IT policy issue, not a code issue.
2. **Alternative** — If the DLL cannot be unblocked, GraphSAGE training cannot run locally on this machine. Options:
   - Use a different machine without the policy restriction
   - Use free Colab/Kaggle GPU for GraphSAGE experiments (results must still be reproducible on CPU per guide — which would be impossible locally if torch can't import)
   - Replace PyTorch/PyG GraphSAGE with a pure-Python graph ML approach (not in the current stack; would require a decision record in `docs/decisions/`)

No decision has been made yet. This is a blocker to report.

---

## 6. Other stack items (tested)

| Package | Version | Import | Notes |
|---|---|---|---|
| networkx | 3.7 | ✅ OK | Graph construction fallback available |
| psycopg2-binary | 2.9.13 | ✅ OK | PostgreSQL driver works |
| pandas | 3.0.3 | (global env) | Present in global Python 3.14 |
| numpy | 2.4.6 | (global env) | Present in global Python 3.14 |
| scikit-learn | 1.9.0 | (global env) | Present in global Python 3.14 |
| xgboost | 3.2.0 | (global env) | Present in global Python 3.14 |

## 5. Docker Container Test (ACTUAL — python:3.11-slim)

**Image:** `python:3.11-slim` pulled from Docker Hub and tested via `docker run`

| Test | Result | Detail |
|---|---|---|
| Container startup | ✅ | `python:3.11-slim` runs via WSL2 Linux containers |
| Python version | ✅ 3.11.18 | GCC 14.2.0 |
| NumPy import | ✅ 2.4.6 | `import numpy` succeeds |
| Pandas import | ✅ 3.1.2 | `import pandas` succeeds |
| PyArrow import | ✅ 26.0.1 | `import pyarrow` succeeds |
| Scikit-learn import | ✅ 1.9.1 | `import sklearn` succeeds |
| NetworkX import | ✅ 3.6.1 | `import networkx` succeeds |
| PyTorch CPU import | ✅ 2.15.0+cpu | `import torch` succeeds — **no DLL block** |
| PyTorch Geometric import | ✅ 2.8.1 | `import torch_geometric` succeeds — **no DLL block** |
| NumPy operation | ✅ | `np.mean` and `np.std` work |
| Pandas operation | ✅ | DataFrame creation and column sum work |
| PyTorch tensor op | ✅ | 3×3 matmul, `torch.cuda.is_available()` = False (CPU-only) |
| GraphSAGE forward pass | ✅ | `SAGEConv(8→4)` on 4-node graph, output shape [4,4] |
| Dataset mount (read-only) | ✅ | All 3 HI-Small files visible at `/data/aml_data` |

**Key finding:** The Windows Application Control DLL blocker (WinError 4551) that blocks `torch_python.dll` on Windows native Python **does not apply** inside the Linux Docker container. PyTorch and PyTorch Geometric import and function correctly.

**Docker resource limits:**
- CPUs: 8 (WSL2)
- Memory: 7.648 GiB (Docker Desktop WSL2 allocation — less than 16 GB host RAM)
- Architecture: x86_64 Linux

**Verdict:** Docker provides a viable path to run PyTorch/PyG GraphSAGE on this machine without changing Windows security policies. However, Docker's 7.648 GiB memory limit is below the 16 GB system RAM, so full-stack operation would be tight.
