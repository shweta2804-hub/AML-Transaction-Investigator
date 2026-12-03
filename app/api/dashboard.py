"""Dashboard router (protected)."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.schemas.api import DashboardResponse
from app.services import dashboard

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardResponse)
def read_dashboard(user=Depends(get_current_user)):
    return DashboardResponse(**dashboard.get_dashboard())