from datetime import timedelta

from app.core.security import create_access_token, hash_password
from app.models.user import User


def test_registration_login_and_me_contract(client):
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "  A Citizen  ",
            "email": "Citizen@Example.com",
            "password": "strong-password-123",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["name"] == "A Citizen"
    assert registration.json()["email"] == "citizen@example.com"
    assert "password_hash" not in registration.json()

    login = client.post(
        "/api/auth/login",
        json={"identifier": "citizen@example.com", "password": "strong-password-123"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"

    me = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "citizen@example.com"
    assert "password_hash" not in me.json()


def test_registration_rejects_duplicate_email_case_insensitively(client):
    payload = {
        "name": "Citizen",
        "email": "citizen@example.com",
        "password": "strong-password-123",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    payload["email"] = "CITIZEN@example.com"
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_registration_validates_email_and_password(client):
    base = {"name": "Citizen", "email": "citizen@example.com", "password": "short"}
    assert client.post("/api/auth/register", json=base).status_code == 422
    base["password"] = "strong-password-123"
    base["email"] = "not-an-email"
    assert client.post("/api/auth/register", json=base).status_code == 422


def test_login_rejects_wrong_password_and_supports_legacy_username(client, db_factory):
    with db_factory() as db:
        user = User(
            name="Legacy",
            username="legacy@example.com",
            full_name="Legacy",
            email="legacy@example.com",
            password_hash=hash_password("strong-password-123"),
            role="CITIZEN",
            status="ACTIVE",
            is_active=True,
        )
        db.add(user)
        db.commit()

    wrong = client.post(
        "/api/auth/login",
        json={"username": "legacy@example.com", "password": "wrong-password"},
    )
    assert wrong.status_code == 401
    valid = client.post(
        "/api/auth/login",
        json={"username": "legacy@example.com", "password": "strong-password-123"},
    )
    assert valid.status_code == 200


def test_missing_invalid_and_expired_tokens_are_unauthorized(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer not-a-jwt"},
    ).status_code == 401

    expired = create_access_token(
        {"sub": "1"}, expires_delta=timedelta(seconds=-1)
    )
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert response.status_code == 401
