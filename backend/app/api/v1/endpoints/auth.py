from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import AuditAction
from app.models.user import User
from app.schemas import LoginRequest, TokenResponse, UserOut
from app.security.deps import get_current_user
from app.security.tokens import create_access_token
from app.services import audit_service, auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = auth_service.authenticate(
        db,
        payload.username,
        payload.password,
        ip_address=request.client.host if request.client else None,
    )
    token, expires_in = create_access_token(user.id, user.role)
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserOut.model_validate(user)
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    audit_service.record(
        db,
        action=AuditAction.LOGOUT,
        actor=current_user,
        entity_type="user",
        entity_id=current_user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"detail": "Logged out. Discard the access token on the client."}
