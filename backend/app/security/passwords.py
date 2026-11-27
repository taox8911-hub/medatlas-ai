from __future__ import annotations

import bcrypt

MAX_PASSWORD_BYTES = 72


class PasswordError(ValueError):
    pass


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise PasswordError("Password must be at most 72 bytes when UTF-8 encoded.")
    if len(password) < 8:
        raise PasswordError("Password must contain at least 8 characters.")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False
