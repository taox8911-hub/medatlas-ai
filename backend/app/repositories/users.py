from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, user_id: str) -> User | None:
        return self.db.get(User, user_id)

    def get_by_username(self, username: str) -> User | None:
        return self.db.scalar(select(User).where(User.username == username))

    def list_all(self, offset: int = 0, limit: int = 100) -> list[User]:
        return list(
            self.db.scalars(select(User).order_by(User.created_at).offset(offset).limit(limit))
        )

    def add(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def count(self) -> int:
        from sqlalchemy import func

        return int(self.db.scalar(select(func.count()).select_from(User)) or 0)
