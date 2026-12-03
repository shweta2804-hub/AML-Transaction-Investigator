"""Environment-based configuration (no hard-coded secrets).

Reads .env if present (simple KEY=VALUE parser, no extra dependency), then
falls back to process environment. Only placeholder defaults are used for
non-secret values; secrets have NO default and must be provided.
"""
from __future__ import annotations

import os
from dataclasses import dataclass


def _load_dotenv(path: str = ".env") -> None:
    """Minimal .env loader: sets vars that are not already in the environment."""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            os.environ.setdefault(key, val)


@dataclass(frozen=True)
class Settings:
    user: str
    password: str
    db: str
    host: str
    port: int
    test_db: str
    dataset_version: str
    model_version: str


def get_settings() -> Settings:
    _load_dotenv()
    return Settings(
        user=os.environ.get("POSTGRES_USER", "aml_user"),
        password=os.environ.get("POSTGRES_PASSWORD", ""),
        db=os.environ.get("POSTGRES_DB", "aml"),
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        test_db=os.environ.get("POSTGRES_TEST_DB", "aml_test"),
        dataset_version=os.environ.get("DATASET_VERSION", "hi_small_v1"),
        model_version=os.environ.get("MODEL_VERSION", "phase6_v1"),
    )


def database_url(test: bool = False) -> str:
    s = get_settings()
    db = s.test_db if test else s.db
    return f"postgresql+psycopg2://{s.user}:{s.password}@{s.host}:{s.port}/{db}"