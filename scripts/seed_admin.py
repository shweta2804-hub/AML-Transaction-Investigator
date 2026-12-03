"""Idempotent admin seeding (Phase 9).

Reads ADMIN_EMAIL and ADMIN_PASSWORD from the environment (never hardcoded).
Hashes the password (bcrypt) and creates the admin if absent; never prints secrets.

Run in aml-py9 with POSTGRES_* and ADMIN_EMAIL/ADMIN_PASSWORD env set:
    python scripts/seed_admin.py
"""
from __future__ import annotations

import os
import sys

from sqlalchemy import select

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.models import User  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from db.connection import session_scope  # noqa: E402


def main() -> None:
    email = os.environ.get("ADMIN_EMAIL", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    if not email or not password:
        print("ADMIN_EMAIL / ADMIN_PASSWORD not set; nothing to seed.")
        return
    with session_scope() as s:
        existing = s.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if existing is not None:
            print(f"Admin already exists (idempotent no-op): role={existing.role} active={existing.is_active}")
            return
        s.add(User(email=email, password_hash=hash_password(password),
                   role="admin", is_active=True))
        print("Admin user created.")


if __name__ == "__main__":
    main()