#!/usr/bin/env python3
"""Comprehensive ML stack test inside python:3.11-slim Docker container."""
import sys
import subprocess
import importlib

def run(cmd, check=True):
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"FAILED: {cmd}")
        print(f"STDOUT: {result.stdout}")
        print(f"STDERR: {result.stderr}")
        sys.exit(1)
    return result

print("=" * 60)
print("STEP 1: Python and pip versions")
print("=" * 60)
print(sys.version)
run("python --version")
run("pip --version")

print("\n" + "=" * 60)
print("STEP 2: Install packages")
print("=" * 60)
run("pip install --quiet numpy pandas pyarrow scikit-learn networkx")

print("\nInstalling PyTorch CPU...")
run("pip install --quiet torch --index-url https://download.pytorch.org/whl/cpu", check=False)

print("\nInstalling PyTorch Geometric...")
run("pip install --quiet torch_geometric", check=False)

print("\n" + "=" * 60)
print("STEP 3: Import tests")
print("=" * 60)

packages = [
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("pyarrow", "pyarrow"),
    ("sklearn", "scikit-learn"),
    ("networkx", "networkx"),
    ("torch", "torch"),
    ("torch_geometric", "torch_geometric"),
]

all_ok = True
for mod_name, pkg_name in packages:
    try:
        mod = importlib.import_module(mod_name)
        version = getattr(mod, "__version__", "unknown")
        print(f"  ✅ {pkg_name}: {version}")
    except Exception as e:
        print(f"  ❌ {pkg_name}: IMPORT FAILED - {e}")
        all_ok = False

if not all_ok:
    sys.exit(1)

print("\n" + "=" * 60)
print("STEP 4: NumPy and Pandas operations")
print("=" * 60)

import numpy as np
arr = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
print(f"  NumPy mean: {np.mean(arr):.4f}")
print(f"  NumPy std: {np.std(arr):.4f}")

import pandas as pd
df = pd.DataFrame({"a": [1, 2, 3], "b": [4.0, 5.0, 6.0]})
print(f"  Pandas DataFrame shape: {df.shape}")
print(f"  Pandas column 'a' sum: {df['a'].sum()}")

print("\n" + "=" * 60)
print("STEP 5: PyTorch tensor operation")
print("=" * 60)

import torch
x = torch.randn(3, 3)
y = torch.randn(3, 3)
z = torch.matmul(x, y)
print(f"  Tensor matmul shape: {z.shape}")
print(f"  CUDA available: {torch.cuda.is_available()}")

print("\n" + "=" * 60)
print("STEP 6: Minimal GraphSAGE forward pass")
print("=" * 60)

from torch_geometric.data import Data
from torch_geometric.nn import SAGEConv

# Simple graph: 4 nodes, 4 edges (square)
edge_index = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 0]], dtype=torch.long)
x = torch.randn(4, 8)  # 4 nodes, 8 features

conv = SAGEConv(8, 4)
out = conv(x, edge_index)
print(f"  GraphSAGE input shape: {x.shape}")
print(f"  GraphSAGE output shape: {out.shape}")
print(f"  Output sample: {out[0].detach().numpy()}")

print("\n" + "=" * 60)
print("ALL TESTS PASSED")
print("=" * 60)