# Docker ML Environment Test — Actual Execution Report

**Project:** AML Transaction Investigator
**Date:** 2026-12-02
**Goal:** Establish a working Linux-based Python 3.11 ML environment via Docker (CPU-only), without touching the Windows venvs.
**Status:** **DONE — all tests passed with captured output below.**

---

## 1. Docker availability check

Command:
```
docker version
docker info --format "{{.OSType}} | server={{.ServerVersion}} | mem={{.MemTotal}} | cpus={{.NCPU}}"
```

Actual output (trimmed):
```
Client:
 Version:           29.7.2
 API version:       1.55
 OS/Arch:           windows/amd64
 Context:           desktop-linux

Server: Docker Desktop 4.90.0 (238679)
 Engine:
  Version:           29.7.2
  OS/Arch:           linux/amd64
 containerd: v2.3.3
 runc: 1.4.3
```
```
linux | server=29.7.2 | mem=8212054016 | cpus=8
```

**Meaning:** Docker Desktop is running; the Linux container engine is available (`OSType=linux`). Engine memory ≈ 7.648 GiB (8,212,054,016 bytes), 8 CPUs. The Windows venvs (`.venv`, `.venv311`) were **not** modified.

Image used:
```
python:3.11-slim | id=7032841967d0 | size=189MB
```

---

## 2. Test command

The existing `scripts/docker_test_ml_stack.py` was executed inside the container with `scripts/` mounted read-only:
```
docker run --rm -v "C:\Users\shwet\OneDrive\Desktop\AML\scripts:/test:ro" python:3.11-slim sh -c "python /test/docker_test_ml_stack.py"
```

The script installs CPU-only wheels and runs import, NumPy/Pandas, PyTorch tensor, and a GraphSAGE forward-pass test.

---

## 3. Actual output (verbatim)

```
/usr/local/lib/python3.11/site-packages/torch/jit/_script.py:1491: FutureWarning: `torch.jit.script` is deprecated. Please switch to `torch.compile` or `torch.export`.
  warnings.warn(
============================================================
STEP 1: Python and pip versions
============================================================
3.11.18 (main, Nov 24 2026, 05:00:19) [GCC 14.2.0]

============================================================
STEP 2: Install packages
============================================================

Installing PyTorch CPU...

Installing PyTorch Geometric...

============================================================
STEP 3: Import tests
============================================================
  ✅ numpy: 2.4.6
  ✅ pandas: 3.1.2
  ✅ pyarrow: 26.0.1
  ✅ scikit-learn: 1.9.1
  ✅ networkx: 3.6.1
  ✅ torch: 2.15.0+cpu
  ✅ torch_geometric: 2.8.1

============================================================
STEP 4: NumPy and Pandas operations
============================================================
  NumPy mean: 3.0000
  NumPy std: 1.4142
  Pandas DataFrame shape: (3, 2)
  Pandas column 'a' sum: 6

============================================================
STEP 5: PyTorch tensor operation
============================================================
  Tensor matmul shape: torch.Size([3, 3])
  CUDA available: False

============================================================
STEP 6: Minimal GraphSAGE forward pass
============================================================
  GraphSAGE input shape: torch.Size([4, 8])
  GraphSAGE output shape: torch.Size([4, 4])
  Output sample: [ 0.4998543   0.76326966  0.4894749  -1.4525201 ]

============================================================
ALL TESTS PASSED
============================================================
```

---

## 4. Verified versions

| Component | Version | Import |
|---|---|---|
| Python | 3.11.18 (GCC 14.2.0) | ✅ |
| pip | available | ✅ |
| NumPy | 2.4.6 | ✅ |
| pandas | 3.1.2 | ✅ |
| PyArrow | 26.0.1 | ✅ |
| scikit-learn | 1.9.1 | ✅ |
| NetworkX | 3.6.1 | ✅ |
| PyTorch (CPU) | 2.15.0+cpu | ✅ |
| PyTorch Geometric | 2.8.1 | ✅ |

- CUDA available: **False** (CPU-only, as intended).
- GraphSAGE: `SAGEConv(8→4)` on a 4-node graph produced output shape `[4, 4]`.

---

## 5. Errors / warnings

- **No blocking errors.** All imports and operations succeeded.
- One non-fatal warning: `FutureWarning: torch.jit.script is deprecated`. It did not affect any result.

---

## 6. Interpretation

- The Windows Application Control DLL block (WinError 4551 on `torch_python.dll`) **does not occur** inside the Linux container. PyTorch and PyTorch Geometric import and run correctly.
- This run is the **saved execution evidence** that the earlier feasibility report lacked. The Docker path is now **verified (DONE)** for a minimal CPU ML stack.
- Resource use stayed within limits: engine memory ~7.648 GiB, 8 CPUs; no GPU used.

## 7. Not tested (out of scope)

- Full-stack (API + PostgreSQL + frontend + Ollama) within 7.648 GiB.
- Model training, PostgreSQL loading, API, or Ollama.
- The Windows venvs remain the only native option and are still blocked by policy.