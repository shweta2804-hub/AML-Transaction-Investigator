"""Phase 4 tests: graph identity, strict-historical sampling, leakage guards,
vectorized prior counts, edge-feature safety. Small fixtures (fast).

Run in Docker:
    python -m pytest -q tests/test_phase4.py
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import graph_phase4 as G  # noqa: E402


def test_composite_identity_distinct_banks():
    fb = np.array([1, 1]); fa = np.array(["A", "A"])
    tb = np.array([2, 2]); ta = np.array(["B", "B"])
    fs, ts = G.make_node_keys(fb, fa, tb, ta)
    assert fs[0] == "1|A" and ts[0] == "2|B"
    # same account, different bank -> different node
    fb2 = np.array([1, 2]); fa2 = np.array(["A", "A"])
    fs2, _ = G.make_node_keys(fb2, fa2, tb, ta)
    assert fs2[0] != fs2[1]


def test_build_csr_and_prior_strict():
    # edges: (src0->2 @t1),(src0->3 @t2),(src0->4 @t3)
    src = np.array([0, 0, 0]); dst = np.array([2, 3, 4])
    t = np.array([10, 20, 30]); w = np.array([1, 1, 1], dtype=np.float32)
    csr = G.build_csr(src, dst, t, w, num_nodes=5)
    assert G.prior_count(csr, 0, 10) == 0   # strictly < 10
    assert G.prior_count(csr, 0, 20) == 1
    assert G.prior_count(csr, 0, 30) == 2
    assert G.prior_count(csr, 0, 40) == 3


def test_same_timestamp_excluded():
    # two edges from node0 at SAME time T
    src = np.array([0, 0]); dst = np.array([2, 3])
    t = np.array([20, 20]); w = np.array([1, 1], dtype=np.float32)
    csr = G.build_csr(src, dst, t, w, num_nodes=4)
    # a target at T=20 sees NOTHING (same-timestamp excluded)
    assert G.prior_count(csr, 0, 20) == 0
    nb = G.sample_neighbors(csr, 0, 20, 5, np.random.RandomState(0))
    assert len(nb) == 0


def test_target_edge_excluded_via_strict_time():
    # edges: 0->2 @t1=10, 0->3 @t2=20. Target = edge 0->3 at T=20.
    src = np.array([0, 0]); dst = np.array([2, 3])
    t = np.array([10, 20]); w = np.array([1, 1], dtype=np.float32)
    csr = G.build_csr(src, dst, t, w, num_nodes=4)
    nb = G.sample_neighbors(csr, 0, 20, 5, np.random.RandomState(0))
    assert 3 not in nb   # target edge (to node3 @t2) excluded by strict time
    assert 2 in nb       # strictly-earlier edge @t1 is allowed


def test_vectorized_prior_counts():
    src = np.array([0, 0, 1]); dst = np.array([2, 3, 2])
    t = np.array([10, 20, 15]); train = np.array([True, True, False])
    po, pi = G.vectorized_prior_counts(src, dst, t, train)
    # edge0 (0->2 @10): prior_out 0
    assert po[0] == 0
    # edge1 (0->3 @20): prior_out 1 (edge0 earlier)
    assert po[1] == 1
    # edge2 (1->2 @15, val): prior_out 0 (no train edge from 1)
    assert po[2] == 0
    # prior_in for edge2 (dst2): train edges into 2 before 15: edge0 @10 -> 1
    assert pi[2] == 1


def test_edge_feature_safety():
    G.assert_edge_features_safe(G.EDGE_FEATURE_COLS)  # must not raise
    with pytest.raises(ValueError):
        G.assert_edge_features_safe(G.EDGE_FEATURE_COLS + ["is_laundering"])


def test_node_features_shape():
    src = np.array([0, 0]); dst = np.array([1, 2])
    t = np.array([10, 20]); w = np.array([1, 2], dtype=np.float32)
    co = G.build_csr(src, dst, t, w, 3)
    ci = G.build_csr(dst, src, t, w, 3)
    nf = G.node_features_from_csr(co, ci, 3)
    assert nf.shape == (3, 5)
    assert nf[0, 4] == 1.0   # node0 seen
    assert nf[2, 4] == 1.0   # node2 seen (receiver)