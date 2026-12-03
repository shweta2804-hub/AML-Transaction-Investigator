"""Authentication router: login (public) and current-user (protected)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.api.deps import get_current_user, get_db, require_role
from app.core.models import User
from app.core.security import create_access_token, verify_password
from app.schemas.api import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, s=Depends(get_db)):
    user = s.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash) or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    token = create_access_token(user.email, user.role)
    return TokenResponse(access_token=token, role=user.role, email=user.email)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut(user_id=str(user.user_id), email=user.email, role=user.role,
                   is_active=user.is_active, created_at=user.created_at)


@router.get("/admin-only")
def admin_only(user: User = Depends(require_role("admin"))):
    return {"role": user.role, "email": user.email}