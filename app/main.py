"""FastAPI application entrypoint (Phase 9)."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, dashboard, investigations, transactions
from app.core import config

app = FastAPI(title="AML Transaction Investigator API", version="9.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(transactions.router)
app.include_router(investigations.router)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}