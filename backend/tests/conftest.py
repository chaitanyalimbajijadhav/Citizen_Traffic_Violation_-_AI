import os

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("JWT_SECRET", "test-only-secret-that-is-long-enough-123456")

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db import database as database_module
from app.main import app
from app.models.user import User


@pytest.fixture
def db_factory() -> Iterator[sessionmaker]:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def client(db_factory, monkeypatch, tmp_path) -> Iterator[TestClient]:
    monkeypatch.setattr(database_module, "SessionLocal", db_factory)
    monkeypatch.setattr(settings, "evidence_storage_path", tmp_path)
    with TestClient(app) as test_client:
        yield test_client


def create_user(
    db_factory,
    *,
    email: str,
    role: str = "CITIZEN",
    password: str = "strong-password-123",
) -> tuple[int, str]:
    with db_factory() as db:
        user = User(
            name=email.split("@", 1)[0],
            username=email,
            full_name=email.split("@", 1)[0],
            email=email,
            password_hash=hash_password(password),
            role=role,
            status="ACTIVE",
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
    return user_id, create_access_token({"sub": str(user_id), "role": role})


@pytest.fixture
def citizen(db_factory) -> tuple[int, str]:
    return create_user(db_factory, email="citizen@example.com")


@pytest.fixture
def admin(db_factory) -> tuple[int, str]:
    return create_user(db_factory, email="admin@example.com", role="ADMIN")


@pytest.fixture
def rto(db_factory) -> tuple[int, str]:
    return create_user(db_factory, email="rto@example.com", role="RTO")
