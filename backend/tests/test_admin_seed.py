import pytest

from app.cli.seed_admin import (
    ensure_admin_account,
    list_admin_accounts,
)
from app.core.security import verify_password
from app.models.user import User


def test_seeded_admin_can_login_and_is_verified_by_me(client, db_factory):
    email = "rto-admin@example.gov"
    password = "local-test-password-2026"
    with db_factory() as db:
        account, created = ensure_admin_account(
            db,
            email=email,
            full_name="RTO Admin",
            password=password,
        )
        assert created is True
        stored_user = db.get(User, account.id)
        assert stored_user is not None
        assert stored_user.role == "ADMIN"
        assert stored_user.is_active is True
        assert stored_user.password_hash != password
        assert verify_password(password, stored_user.password_hash)
        assert list_admin_accounts(db) == [account]

    login = client.post(
        "/api/auth/login",
        json={"identifier": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    current_user = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert current_user.status_code == 200
    assert current_user.json()["role"] == "ADMIN"


def test_seed_updates_existing_admin_without_creating_a_duplicate(
    client, db_factory, admin
):
    with db_factory() as db:
        original = db.query(User).filter(User.email == "admin@example.com").one()
        original.is_active = False
        original_hash = original.password_hash
        db.commit()

        account, created = ensure_admin_account(
            db,
            email="admin@example.com",
            full_name=None,
            password="replacement-test-password",
        )

        assert created is False
        assert account.is_active is True
        assert len(list_admin_accounts(db)) == 1
        updated = db.get(User, account.id)
        assert updated is not None
        assert updated.password_hash != original_hash
        assert verify_password("replacement-test-password", updated.password_hash)
        assert not verify_password("strong-password-123", updated.password_hash)

        login = client.post(
            "/api/auth/login",
            json={
                "identifier": "admin@example.com",
                "password": "replacement-test-password",
            },
        )
        assert login.status_code == 200
        current_user = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        )
        assert current_user.status_code == 200
        assert current_user.json()["role"] == "ADMIN"


def test_seed_does_not_promote_an_existing_non_admin_user(db_factory):
    with db_factory() as db:
        user = User(
            name="Citizen",
            username="existing@example.gov",
            full_name="Existing Citizen",
            email="existing@example.gov",
            password_hash="existing-hash",
            role="CITIZEN",
            status="ACTIVE",
            is_active=True,
        )
        db.add(user)
        db.commit()

        with pytest.raises(ValueError, match="no role was changed"):
            ensure_admin_account(
                db,
                email="existing@example.gov",
                full_name=None,
                password="a-valid-local-password",
            )

        db.refresh(user)
        assert user.role == "CITIZEN"


@pytest.mark.parametrize(
    ("email", "full_name", "password", "message"),
    [
        ("not-an-email", "RTO Admin", "a-valid-long-password", "valid email"),
        ("admin@example.gov", "RTO Admin", "short", "at least 8"),
        ("admin@example.gov", " ", "a-valid-long-password", "full name"),
    ],
)
def test_seed_validates_new_admin_input(db_factory, email, full_name, password, message):
    with db_factory() as db:
        with pytest.raises(ValueError, match=message):
            ensure_admin_account(db, email, full_name, password)
        assert list_admin_accounts(db) == []
