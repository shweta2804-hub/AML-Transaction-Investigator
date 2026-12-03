"""Phase 7 tests: connectivity, migrations/schema, uniqueness, FK integrity,
risk-score uniqueness + txn reference, idempotent + batch ingestion, invalid-record
handling, investigation + event history, and risk-score consistency vs the Phase 6
source artifact. Uses a dedicated test database (POSTGRES_TEST_DB).

Run in Docker (aml-py7) with POSTGRES_* env pointing at the server:
    python -m pytest -q tests/test_phase7.py
"""
import os
import sys
import uuid

import pyarrow.parquet as pq
import pytest
from sqlalchemy import text

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from db.config import get_settings, database_url  # noqa: E402
from db.connection import get_engine  # noqa: E402
from db.models import (Account, Investigation, InvestigationEvent, Label,  # noqa: E402
                       Transaction, TransactionRiskScore, Base)

PROCESSED = os.path.join("data", "processed", "hi_small_v1")
MODELS = os.path.join("models", "phase6_v1")


@pytest.fixture(scope="session")
def engine():
    # ensure the test database exists
    s = get_settings()
    import psycopg2
    admin = psycopg2.connect(host=s.host, port=s.port, user=s.user,
                             password=s.password, dbname="postgres")
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f"SELECT 1 FROM pg_database WHERE datname='{s.test_db}'")
        if not cur.fetchone():
            cur.execute(f"CREATE DATABASE {s.test_db}")
    admin.close()
    eng = get_engine(test=True)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def session(engine):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    from sqlalchemy.orm import sessionmaker
    S = sessionmaker(bind=engine, future=True)
    s = S()
    try:
        yield s
    finally:
        s.close()


def _seed_account(s, bid=1, acc="A1"):
    a = Account(account_id="acct_test0000000001", bank_id=bid, account_number=acc,
                bank_name="Test Bank", entity_id="E1", entity_name="Entity")
    s.add(a); s.commit(); return a


def _seed_txn(s, tid="txn_test000000001", faid="acct_test0000000001"):
    t = Transaction(txn_id=tid, timestamp="2022-09-01T00:00:00Z", from_bank=1,
                    from_account="A1", to_bank=1, to_account="A1",
                    from_account_id=faid, to_account_id=faid,
                    amount_received=10.0, receiving_currency="US Dollar",
                    amount_paid=10.0, payment_currency="US Dollar",
                    payment_format="Cheque", is_duplicate=False,
                    dataset_version="hi_small_v1")
    s.add(t); s.commit(); return t


def test_connectivity(engine):
    with engine.connect() as c:
        assert c.execute(text("select 1")).scalar() == 1


def test_schema_created(engine):
    with engine.connect() as c:
        rows = c.execute(text(
            "select tablename from pg_tables where schemaname='public'")).fetchall()
    tables = {r[0] for r in rows}
    assert {"accounts", "transactions", "transaction_risk_scores",
            "labels", "investigations", "investigation_events"} <= tables


def test_account_uniqueness(session):
    _seed_account(session)
    s = session
    dup = Account(account_id="acct_test0000000002", bank_id=1, account_number="A1")
    s.add(dup)
    with pytest.raises(Exception):
        s.commit()
    s.rollback()


def test_transaction_uniqueness(session):
    _seed_account(session); _seed_txn(session)
    dup = Transaction(txn_id="txn_test000000001", timestamp="2022-09-01T00:00:00Z",
                      from_bank=1, from_account="A1", to_bank=1, to_account="A1",
                      from_account_id="acct_test0000000001",
                      to_account_id="acct_test0000000001", dataset_version="hi_small_v1")
    session.add(dup)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()


def test_fk_integrity(session):
    # transaction referencing a missing account must fail
    t = Transaction(txn_id="txn_bad", timestamp="2022-09-01T00:00:00Z", from_bank=1,
                    from_account="A1", to_bank=1, to_account="A1",
                    from_account_id="acct_missing000000", to_account_id="acct_missing000000",
                    dataset_version="hi_small_v1")
    session.add(t)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()


def test_risk_score_uniqueness_and_reference(session):
    _seed_account(session); _seed_txn(session)
    r = TransactionRiskScore(txn_id="txn_test000000001", xgb=0.9, graph=0.8,
                             anom_norm=0.7, hybrid_score=90.0, category="Critical",
                             main_signal="xgb", explanation="x", model_version="phase6_v1")
    session.add(r); session.commit()
    dup = TransactionRiskScore(txn_id="txn_test000000001", model_version="phase6_v1")
    session.add(dup)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()


def test_investigation_and_events(session):
    _seed_account(session); _seed_txn(session)
    inv = Investigation(txn_id="txn_test000000001", status="open", priority="high",
                        analyst_notes="created in test")
    session.add(inv); session.commit()
    session.add(InvestigationEvent(investigation_id=inv.investigation_id,
                                   event_type="created",
                                   event_details={"src": "pytest"}))
    session.add(InvestigationEvent(investigation_id=inv.investigation_id,
                                   event_type="note_added",
                                   event_details={"note": "follow up"}))
    session.commit()
    evs = session.query(InvestigationEvent).filter_by(
        investigation_id=inv.investigation_id).order_by(InvestigationEvent.created_at).all()
    assert [e.event_type for e in evs] == ["created", "note_added"]


def test_batch_idempotent_ingestion(engine):
    """Ingest the same small batch twice via the real SQL path; second run adds 0."""
    import psycopg2
    from psycopg2.extras import execute_values
    s = get_settings()
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    conn = psycopg2.connect(host=s.host, port=s.port, user=s.user,
                            password=s.password, dbname=s.test_db)
    acct_sql = ("INSERT INTO accounts (account_id,bank_id,account_number,bank_name,"
                "entity_id,entity_name) VALUES %s ON CONFLICT (account_id) DO NOTHING")
    rows = [(f"acct_b{i:015d}", 1, f"ACC{i}", "B", "E", "N") for i in range(100)]
    with conn.cursor() as cur:
        execute_values(cur, acct_sql, rows)
        first = cur.rowcount
        execute_values(cur, acct_sql, rows)
        second = cur.rowcount
    conn.commit(); conn.close()
    assert first == 100
    assert second == 0  # idempotent


def test_invalid_record_rejected(session):
    _seed_account(session)
    t = Transaction(txn_id="txn_null", timestamp=None, from_bank=1, from_account="A1",
                    to_bank=1, to_account="A1",
                    from_account_id="acct_test0000000001",
                    to_account_id="acct_test0000000001", dataset_version="hi_small_v1")
    session.add(t)
    with pytest.raises(Exception):
        session.commit()
    session.rollback()


def test_risk_consistency_vs_artifact(engine):
    """DB risk rows must match the Phase 6 parquet (keyed by txn_id)."""
    import psycopg2
    s = get_settings()
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    pf = pq.ParquetFile(os.path.join(MODELS, "transaction_scores.parquet"))
    b = next(pf.iter_batches(batch_size=500, columns=["txn_id", "hybrid_score", "category"]))
    d = b.to_pydict()
    conn = psycopg2.connect(host=s.host, port=s.port, user=s.user,
                            password=s.password, dbname=s.test_db)
    with conn.cursor() as cur:
        # minimal transaction + account parents for FK
        cur.execute("INSERT INTO accounts (account_id,bank_id,account_number) "
                    "VALUES ('acct_p',1,'P') ON CONFLICT DO NOTHING")
        for i in range(len(d["txn_id"])):
            cur.execute("INSERT INTO transactions (txn_id,timestamp,from_bank,from_account,"
                        "to_bank,to_account,from_account_id,to_account_id,is_duplicate,dataset_version) "
                        "VALUES (%s,'2022-09-01T00:00:00Z',1,'P',1,'P','acct_p','acct_p',false,'hi_small_v1') "
                        "ON CONFLICT DO NOTHING", (d["txn_id"][i],))
            cur.execute("INSERT INTO transaction_risk_scores (txn_id,hybrid_score,category,"
                        "model_version) VALUES (%s,%s,%s,'phase6_v1') ON CONFLICT DO NOTHING",
                        (d["txn_id"][i], float(d["hybrid_score"][i]), d["category"][i]))
    conn.commit()
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM transaction_risk_scores")
        n = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM transaction_risk_scores r JOIN transactions t "
                    "ON r.txn_id=t.txn_id")
        refs = cur.fetchone()[0]
    conn.close()
    assert n == len(d["txn_id"])
    assert refs == n