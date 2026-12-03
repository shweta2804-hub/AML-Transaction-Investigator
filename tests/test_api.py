"""Phase 9 API tests — isolated on `aml_test` only (never touches prod `aml`).

Run in aml-py9 with POSTGRES_* env pointing at the server:
    python -m pytest -q tests/test_api.py
"""
import os
import sys
from datetime import datetime, timezone

os.environ.setdefault("POSTGRES_DB", "aml_test")
os.environ.setdefault("JWT_SECRET", "testsecret")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.core.models as cm  # noqa: E402  (registers User on Base.metadata)
import db.models as dm  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.services import investigations  # noqa: E402
from db.connection import get_engine  # noqa: E402


@pytest.fixture()
def client():
    eng = get_engine()
    dm.Base.metadata.drop_all(eng); dm.Base.metadata.create_all(eng)
    S = sessionmaker(bind=eng, future=True); s = S()
    s.add(cm.User(email="admin@x", password_hash=hash_password("pw"), role="admin", is_active=True))
    s.add(cm.User(email="analyst@x", password_hash=hash_password("pw"), role="analyst", is_active=True))
    for aid, acc in [("acct_A", "ACC_A"), ("acct_B", "ACC_B")]:
        s.add(dm.Account(account_id=aid, bank_id=1, account_number=acc))
    s.flush()
    base = dict(from_bank=1, from_account="ACC_A", to_bank=1, to_account="ACC_B",
                from_account_id="acct_A", to_account_id="acct_B", receiving_currency="US Dollar",
                payment_currency="US Dollar", is_duplicate=False, dataset_version="hi_small_v1")
    s.add(dm.Transaction(txn_id="txn_a", timestamp=datetime(2022, 9, 5, 12, tzinfo=timezone.utc),
                         amount_received=5000, amount_paid=5000, payment_format="Cheque", **base))
    s.add(dm.Transaction(txn_id="txn_b", timestamp=datetime(2022, 9, 5, 12, tzinfo=timezone.utc),
                         amount_received=10, amount_paid=10, payment_format="ACH", **base))
    s.add(dm.TransactionRiskScore(txn_id="txn_a", hybrid_score=90.0, category="Critical",
                                  main_signal="xgb", xgb=0.9, graph=0.1, anom_norm=0.5,
                                  model_version="phase6_v1"))
    s.commit(); s.close()
    yield TestClient(app)


def _tok(c, email="admin@x"):
    return {"Authorization": f"Bearer {c.post('/auth/login', json={'email': email, 'password': 'pw'}).json()['access_token']}"}


def test_login_ok_and_bad(client):
    assert client.post("/auth/login", json={"email": "admin@x", "password": "pw"}).status_code == 200
    assert client.post("/auth/login", json={"email": "admin@x", "password": "no"}).status_code == 401


def test_login_validation_422(client):
    assert client.post("/auth/login", json={"email": "admin@x"}).status_code == 422


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=_tok(client)).status_code == 200


def test_rbac(client):
    assert client.get("/auth/admin-only", headers=_tok(client, "admin@x")).status_code == 200
    assert client.get("/auth/admin-only", headers=_tok(client, "analyst@x")).status_code == 403


def test_dashboard(client):
    d = client.get("/dashboard", headers=_tok(client)).json()
    assert d["total_transactions"] == 2 and d["scored_transactions"] == 1
    assert d["coverage_pct"] == 50.0


def test_transactions_pagination(client):
    j = client.get("/transactions?limit=1&offset=0", headers=_tok(client)).json()
    assert j["total"] == 2 and len(j["items"]) == 1 and j["limit"] == 1


def test_txn_detail_and_risk(client):
    h = _tok(client)
    t = client.get("/transactions/txn_a", headers=h).json()
    assert t["has_risk_score"] is True and t["sender"]["account_id"] == "acct_A"
    assert client.get("/transactions/txn_a/risk", headers=h).json()["available"] is True
    assert client.get("/transactions/txn_b/risk", headers=h).json()["available"] is False
    assert client.get("/transactions/nope", headers=h).status_code == 404


def test_investigation_lifecycle(client):
    h = _tok(client)
    r = client.post("/investigations", json={"txn_id": "txn_a"}, headers=h)
    assert r.status_code == 201
    iid = r.json()["investigation_id"]
    assert client.get(f"/investigations/{iid}", headers=h).json()["status"] == "completed"
    types = [e["event_type"] for e in client.get(f"/investigations/{iid}/events", headers=h).json()]
    assert "report_generated" in types
    assert client.get(f"/investigations/{iid}/report", headers=h).json()["report"] is not None
    assert client.patch(f"/investigations/{iid}/notes", json={"notes": "n"}, headers=h).status_code == 200
    assert client.post("/investigations", json={"txn_id": "nope"}, headers=h).status_code == 404


def test_duplicate_active_returns_existing(client):
    # create two without executing the background task -> second must be the same active one
    a = investigations.create_investigation("txn_a", "admin@x")
    b = investigations.create_investigation("txn_a", "admin@x")
    assert a["investigation_id"] == b["investigation_id"] and b["existing"] is True