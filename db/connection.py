"""Safe connection / session handling (SQLAlchemy 2.0)."""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .config import database_url

_engine = None
_Session = None


def get_engine(test: bool = False):
    global _engine
    if _engine is None:
        _engine = create_engine(
            database_url(test=test),
            pool_pre_ping=True,   # transparent reconnect / liveness check
            future=True,
        )
    return _engine


def get_session(test: bool = False):
    global _Session
    if _Session is None:
        _Session = sessionmaker(bind=get_engine(test=test), future=True)
    return _Session()


@contextmanager
def session_scope(test: bool = False):
    """Transactional scope: commit on success, rollback on error, always close."""
    s = get_session(test=test)
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()