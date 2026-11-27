from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.users import UserRepository
from app.schemas import UserCreate, UserOut, UserUpdate
from app.security.deps import require_roles
from app.security.passwords import PasswordError, hash_password
from app.services import auth_service

router = APIRouter(prefix="/users", tags=["users"])

ADMIN = Role.ADMIN


@router.get("", response_model=list[UserOut])
def list_users(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    _: User = Depends(require_roles(ADMIN)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    return [UserOut.model_validate(user) for user in UserRepository(db).list_all(offset, limit)]


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    current_user: User = Depends(require_roles(ADMIN)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = auth_service.create_user(
        db,
        username=payload.username,
        password=payload.password,
        email=payload.email,
        full_name=payload.full_name,
        role=payload.role,
        actor=current_user,
    )
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    payload: UserUpdate,
    current_user: User = Depends(require_roles(ADMIN)),
    db: Session = Depends(get_db),
) -> UserOut:
    user = UserRepository(db).get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    if payload.email is not None:
        user.email = payload.email
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.role is not None:
        if user.id == current_user.id and payload.role != Role.ADMIN:
            raise HTTPException(status_code=409, detail="You cannot remove your own admin role.")
        user.role = payload.role.value
    if payload.is_active is not None:
        if user.id == current_user.id and not payload.is_active:
            raise HTTPException(status_code=409, detail="You cannot deactivate your own account.")
        user.is_active = payload.is_active
    if payload.password:
        try:
            user.password_hash = hash_password(payload.password)
        except PasswordError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
