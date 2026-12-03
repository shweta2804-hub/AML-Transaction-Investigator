"""Transaction & risk router (protected)."""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user
from app.schemas.api import (RiskScoreOut, TransactionDetail,
                             TransactionListResponse)
from app.services import transactions

router = APIRouter(tags=["transactions"])


@router.get("/transactions", response_model=TransactionListResponse)
def list_transactions(amount_min: float | None = None, amount_max: float | None = None,
                      currency: str | None = None, from_ts: datetime | None = None,
                      to_ts: datetime | None = None, from_account: str | None = None,
                      to_account: str | None = None,
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                      user=Depends(get_current_user)):
    return TransactionListResponse(**transactions.search_transactions(
        amount_min, amount_max, currency, from_ts, to_ts, from_account, to_account,
        limit, offset))


@router.get("/transactions/{txn_id}", response_model=TransactionDetail)
def get_transaction(txn_id: str, user=Depends(get_current_user)):
    d = transactions.get_transaction(txn_id)
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return TransactionDetail(**d)


@router.get("/transactions/{txn_id}/risk", response_model=RiskScoreOut)
def get_risk(txn_id: str, user=Depends(get_current_user)):
    if transactions.get_transaction(txn_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    return RiskScoreOut(**transactions.get_risk(txn_id))