#!/usr/bin/env python
"""Initialise the database schema and optionally create the first admin user.

Usage:
    python scripts/init_database.py --create-admin
    python scripts/init_database.py --create-admin --admin-password '...'

If no password is supplied, a random password is generated and written to
``data/initial_admin.txt`` (git-ignored).  The password is printed once.
"""

from __future__ import annotations

import argparse
import secrets
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.enums import Role  # noqa: E402
from app.repositories.users import UserRepository  # noqa: E402
from app.services import auth_service  # noqa: E402


def run_migrations() -> None:
    config = Config(str(REPO_ROOT / "backend" / "alembic.ini"))
    config.set_main_option("script_location", str(REPO_ROOT / "backend" / "migrations"))
    config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
    command.upgrade(config, "head")
    print(f"Database migrated: {settings.database_url}")


def create_admin(username: str, password: str, email: str) -> None:
    db = SessionLocal()
    try:
        repo = UserRepository(db)
        if repo.get_by_username(username):
            print(f"Admin '{username}' already exists; no changes made.")
            return
        if repo.count() > 0:
            print("Users already exist. Use the API to create additional users.")
            return
        auth_service.create_user(
            db,
            username=username,
            password=password,
            email=email,
            full_name="Platform Administrator",
            role=Role.ADMIN,
            actor=None,
        )
        settings.data_path.mkdir(parents=True, exist_ok=True)
        credential_file = settings.data_path / "initial_admin.txt"
        credential_file.write_text(
            f"username={username}\npassword={password}\n"
            "Delete this file after the first login and change the password.\n",
            encoding="utf-8",
        )
        print(f"Admin '{username}' created.")
        print(f"Initial password written to: {credential_file}")
        print("Sign in, then change the password and delete that file.")
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create-admin", action="store_true", help="Create the first admin user.")
    parser.add_argument("--admin-username", default="admin")
    parser.add_argument("--admin-password", default=None)
    parser.add_argument("--admin-email", default="admin@example.invalid")
    args = parser.parse_args()

    run_migrations()
    if args.create_admin or args.admin_password:
        password = args.admin_password or secrets.token_urlsafe(12)
        create_admin(args.admin_username, password, args.admin_email)
    else:
        print("Schema ready. Re-run with --create-admin to create the first administrator.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
