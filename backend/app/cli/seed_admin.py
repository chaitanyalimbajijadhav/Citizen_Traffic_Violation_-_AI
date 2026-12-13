from __future__ import annotations

import argparse
import getpass
import os
import sys
from dataclasses import dataclass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, or_, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.user import User

_email_adapter = TypeAdapter(EmailStr)


@dataclass(frozen=True)
class AdminIdentity:
    id: int
    email: str | None
    username: str
    role: str
    is_active: bool


def list_admin_accounts(db: Session) -> list[AdminIdentity]:
    rows = (
        db.query(User.id, User.email, User.username, User.role, User.is_active)
        .filter(User.role == "ADMIN")
        .order_by(User.id)
        .all()
    )
    return [
        AdminIdentity(
            id=row.id,
            email=row.email,
            username=row.username,
            role=row.role,
            is_active=row.is_active,
        )
        for row in rows
    ]


def find_account(db: Session, email: str) -> AdminIdentity | None:
    normalized_email = _normalize_email(email)
    rows = (
        db.query(User.id, User.email, User.username, User.role, User.is_active)
        .filter(
            or_(
                func.lower(User.email) == normalized_email,
                func.lower(User.username) == normalized_email,
            )
        )
        .all()
    )
    if len(rows) > 1:
        raise ValueError("The email and username resolve to multiple accounts.")
    if not rows:
        return None
    row = rows[0]
    return AdminIdentity(
        id=row.id,
        email=row.email,
        username=row.username,
        role=row.role,
        is_active=row.is_active,
    )


def _normalize_email(email: str) -> str:
    try:
        normalized_email = str(_email_adapter.validate_python(email)).lower()
    except ValidationError:
        raise ValueError("Enter a valid email address.") from None
    return normalized_email


def ensure_admin_account(
    db: Session,
    email: str,
    full_name: str | None,
    password: str,
) -> tuple[AdminIdentity, bool]:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": 0x52544F41444D494E},
        )

    normalized_email = _normalize_email(email)
    if len(password) < 8:
        raise ValueError("The password must contain at least 8 characters.")
    if len(password) > 128:
        raise ValueError("The password must not exceed 128 characters.")

    existing = find_account(db, normalized_email)
    if existing and existing.role != "ADMIN":
        raise ValueError(
            "The email belongs to a non-ADMIN account; no role was changed."
        )
    if existing and (
        existing.email is None or existing.email.lower() != normalized_email
    ):
        raise ValueError(
            "The username belongs to an account with a different email; no changes "
            "were made."
        )

    from app.core.security import hash_password

    if existing:
        admin = db.get(User, existing.id)
        if admin is None:
            raise ValueError("The account changed during the operation; retry.")
        admin.password_hash = hash_password(password)
        admin.is_active = True
        created = False
    else:
        if len(normalized_email) > 100:
            raise ValueError("The email must be at most 100 characters.")
        normalized_name = (full_name or "").strip()
        if not normalized_name or len(normalized_name) > 100:
            raise ValueError("The full name must be between 1 and 100 characters.")
        admin = User(
            name=normalized_name,
            username=normalized_email,
            status="ACTIVE",
            full_name=normalized_name,
            email=normalized_email,
            password_hash=hash_password(password),
            role="ADMIN",
            is_active=True,
        )
        db.add(admin)
        created = True

    try:
        db.commit()
        db.refresh(admin)
    except IntegrityError:
        db.rollback()
        raise ValueError(
            "The account could not be created because its email or username "
            "conflicts with an existing account."
        ) from None
    return (
        AdminIdentity(
            id=admin.id,
            email=admin.email,
            username=admin.username,
            role=admin.role,
            is_active=admin.is_active,
        ),
        created,
    )


def _print_admin_accounts(accounts: list[AdminIdentity]) -> None:
    if not accounts:
        print("No ADMIN accounts were found in the configured database.")
        return
    print("Existing ADMIN accounts:")
    for account in accounts:
        state = "active" if account.is_active else "inactive"
        print(
            f"  email={account.email or '(not set)'} "
            f"username={account.username} role={account.role} status={state}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect or securely create/update a target ADMIN account."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="inspect account identifiers without prompting or changing data",
    )
    parser.add_argument(
        "--email",
        default=os.environ.get("ADMIN_EMAIL"),
        help="target admin email (or set ADMIN_EMAIL)",
    )
    args = parser.parse_args()

    try:
        from app.db.database import SessionLocal
    except ValidationError:
        print(
            "Backend configuration is incomplete. Set DATABASE_URL and a valid "
            "JWT_SECRET in backend/.env first.",
            file=sys.stderr,
        )
        return 2

    try:
        with SessionLocal() as db:
            if args.check and not args.email:
                _print_admin_accounts(list_admin_accounts(db))
                return 0

            email = args.email or input("Admin email: ").strip()
            existing = find_account(db, email)
            if args.check:
                if existing:
                    state = "active" if existing.is_active else "inactive"
                    print(
                        f"Account: email={existing.email or '(not set)'} "
                        f"username={existing.username} role={existing.role} "
                        f"status={state}"
                    )
                else:
                    print("No account was found for that email.")
                return 0
            if existing and existing.role != "ADMIN":
                raise ValueError(
                    "The email belongs to a non-ADMIN account; no role was changed."
                )
            if existing and (
                existing.email is None
                or existing.email.lower() != _normalize_email(email)
            ):
                raise ValueError(
                    "The username belongs to an account with a different email; "
                    "no changes were made."
                )

            full_name = None
            if not existing:
                full_name = os.environ.get("ADMIN_FULL_NAME") or input(
                    "Admin full name: "
                ).strip()
            password = getpass.getpass("Admin password (8+ characters): ")
            confirmation = getpass.getpass("Confirm admin password: ")
            if password != confirmation:
                print("Passwords do not match; no account was created.", file=sys.stderr)
                return 2

            account, created = ensure_admin_account(db, email, full_name, password)
            action = "Created" if created else "Updated"
            print(
                f"{action} active ADMIN account: "
                f"email={account.email} username={account.username}"
            )
            return 0
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    except SQLAlchemyError:
        print(
            "Database operation failed. Verify DATABASE_URL, database availability, "
            "and that migrations have been applied.",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
