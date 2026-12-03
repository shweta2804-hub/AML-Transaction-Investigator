"""Investigation router (protected). Delegates to Phase 8 via the service layer."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status

from app.api.deps import get_current_user
from app.schemas.api import (InvestigationCreate, InvestigationEventOut,
                             InvestigationListResponse, InvestigationOut,
                             NotesUpdate, ReportOut)
from app.services import investigations

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.post("", response_model=InvestigationOut, status_code=status.HTTP_201_CREATED)
def create(body: InvestigationCreate, bg: BackgroundTasks,
           user=Depends(get_current_user)):
    res = investigations.create_investigation(body.txn_id, user.email)
    if res.get("error") == "not_found":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Transaction not found")
    if not res.get("existing"):
        bg.add_task(investigations.run_investigation_task,
                    res["investigation_id"], body.txn_id, user.email)
    inv = investigations.get_investigation(res["investigation_id"])
    return InvestigationOut(**inv)


@router.get("", response_model=InvestigationListResponse)
def list_all(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
             user=Depends(get_current_user)):
    return InvestigationListResponse(**investigations.list_investigations(limit, offset))


@router.get("/{investigation_id}", response_model=InvestigationOut)
def get_one(investigation_id: str, user=Depends(get_current_user)):
    inv = investigations.get_investigation(investigation_id)
    if inv is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return InvestigationOut(**inv)


@router.get("/{investigation_id}/events", response_model=list[InvestigationEventOut])
def events(investigation_id: str, user=Depends(get_current_user)):
    if investigations.get_investigation(investigation_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return [InvestigationEventOut(**e) for e in investigations.get_events(investigation_id)]


@router.patch("/{investigation_id}/notes", response_model=InvestigationOut)
def notes(investigation_id: str, body: NotesUpdate, user=Depends(get_current_user)):
    ok = investigations.update_notes(investigation_id, body.notes)
    if not ok:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return InvestigationOut(**investigations.get_investigation(investigation_id))


@router.get("/{investigation_id}/report", response_model=ReportOut)
def report(investigation_id: str, user=Depends(get_current_user)):
    rep = investigations.get_report(investigation_id)
    if rep is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Investigation not found")
    return ReportOut(**rep)