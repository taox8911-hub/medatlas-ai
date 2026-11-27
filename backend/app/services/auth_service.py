from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import AuditAction, Role
from app.models.user import User
from app.security.passwords import PasswordError, hash_password, verify_password
from app.services import audit_service


def authenticate(
    db: Session, username: str, password: str, *, ip_address: str | None = None
) -> User:
    from app.repositories.users import UserRepository

    repo = UserRepository(db)
    user = repo.get_by_username(username)
    if user is None or not verify_password(password, user.password_hash):
        audit_service.record(
            db,
            action=AuditAction.LOGIN_FAILED,
            entity_type="user",
            detail={"username": username},
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled."
        )
    user.last_login_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        action=AuditAction.LOGIN,
        actor=user,
        entity_type="user",
        entity_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def create_user(
    db: Session,
    *,
    username: str,
    password: str,
    email: str | None,
    full_name: str,
    role: Role,
    actor: User | None = None,
) -> User:
    from app.repositories.users import UserRepository

    repo = UserRepository(db)
    if repo.get_by_username(username):
        raise HTTPException(status_code=409, detail="Username already exists.")
    try:
        password_hash = hash_password(password)
    except PasswordError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    user = User(
        username=username,
        password_hash=password_hash,
        email=email,
        full_name=full_name,
        role=role.value,
    )
    repo.add(user)
    audit_service.record(
        db,
        action=AuditAction.USER_CREATED,
        actor=actor,
        entity_type="user",
        entity_id=user.id,
        detail={"username": username, "role": role.value},
    )
    db.commit()
    db.refresh(user)
    return user


def bootstrap_admin(db: Session, username: str, password: str, email: str) -> User | None:
    from app.repositories.users import UserRepository

    repo = UserRepository(db)
    if repo.get_by_username(username) or repo.count() > 0:
        return None
    return create_user(
        db,
        username=username,
        password=password,
        email=email,
        full_name="Platform Administrator",
        role=Role.ADMIN,
        actor=None,
    )
