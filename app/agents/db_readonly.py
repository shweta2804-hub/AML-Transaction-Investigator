"""Read-only database access for investigation workers.

Enforces read-only at the database level with `SET TRANSACTION READ ONLY` as the
first statement of the transaction, so any INSERT/UPDATE/DELETE by a worker fails.
Engines are cached per target (prod vs test) independently of the Phase 7 helper,
so this module never mutates Phase 7 code and never mixes prod/test engines.
"""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine, text

from db.config import database_url

_engines: dict[bool, "object"] = {}


def _engine(test: bool):
    if test not in _engines:
        _engines[test] = create_engine(database_url(test=test),
                                       pool_pre_ping=True, future=True)
    return _engines[test]


@contextmanager
def readonly_connection(test: bool = False):
    """Yield a Connection whose transaction is READ ONLY (writes raise)."""
    conn = _engine(test).connect()
    try:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        yield conn
    finally:
        conn.rollback()
        conn.close()


def query_one(conn, sql: str, **params):
    """Bound-parameter single-row fetch (parameterized; no string interpolation)."""
    return conn.execute(text(sql), params).mappings().first()


def query_all(conn, sql: str, **params):
    return conn.execute(text(sql), params).mappings().all()