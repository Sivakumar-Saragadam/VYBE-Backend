"""Tests wipe the database, so they only run against TEST_DATABASE_URL."""
import os
from types import SimpleNamespace

import pytest
from sqlalchemy.engine import make_url


test_database_url = os.environ.get("TEST_DATABASE_URL")

if not test_database_url:
    pytest.exit("Set TEST_DATABASE_URL to run the tests.", returncode=2)

if "test" not in (make_url(test_database_url).database or ""):
    pytest.exit(
        "TEST_DATABASE_URL must point to a database with 'test' in its name.",
        returncode=2,
    )

# Set before importing the app. Existing variables win over .env, so real
# email and storage credentials are never used.
os.environ.update(
    DATABASE_URL=test_database_url,
    JWT_SECRET_KEY="test-secret-key-that-is-long-enough-for-hs256",
    JWT_ALGORITHM="HS256",
    BREVO_API_KEY="",
    BREVO_SENDER_EMAIL="",
    SUPABASE_URL="",
    SUPABASE_SERVICE_ROLE_KEY="",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.api.v1 import auth as auth_routes  # noqa: E402
from app.core import rate_limit  # noqa: E402
from app.db.database import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import storage_service  # noqa: E402


API = "/api/v1"
PASSWORD = "password123"


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_state(migrated_database):
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users CASCADE"))

    for limiter in (
        rate_limit.login_limiter,
        rate_limit.email_code_minute_limiter,
        rate_limit.email_code_hour_limiter,
    ):
        limiter.reset()


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def sql():
    def run(statement, **params):
        with engine.begin() as connection:
            result = connection.execute(text(statement), params)
            return result.fetchall() if result.returns_rows else None

    return run


@pytest.fixture(autouse=True)
def outbox(monkeypatch):
    """Codes that would have been emailed: (kind, email, code)."""
    sent = []

    monkeypatch.setattr(
        auth_routes,
        "send_verification_email",
        lambda recipient_email, verification_code: sent.append(
            ("verify", recipient_email, verification_code)
        ),
    )
    monkeypatch.setattr(
        auth_routes,
        "send_password_reset_email",
        lambda recipient_email, reset_code: sent.append(
            ("reset", recipient_email, reset_code)
        ),
    )

    return sent


@pytest.fixture
def storage(monkeypatch):
    """Fake Supabase that records uploaded and deleted URLs."""
    calls = SimpleNamespace(uploaded=[], deleted=[])
    ok = SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(storage_service, "SUPABASE_URL", "https://storage.test")
    monkeypatch.setattr(storage_service, "SUPABASE_SERVICE_ROLE_KEY", "key")
    monkeypatch.setattr(
        storage_service.httpx,
        "post",
        lambda url, **kwargs: calls.uploaded.append(url) or ok,
    )
    monkeypatch.setattr(
        storage_service.httpx,
        "delete",
        lambda url, **kwargs: calls.deleted.append(url) or ok,
    )

    return calls


@pytest.fixture
def make_user(client, outbox):
    """Register, verify and sign in a user."""

    def make(email="sam@example.com"):
        response = client.post(
            f"{API}/auth/register",
            json={"full_name": "Test User", "email": email, "password": PASSWORD},
        )
        assert response.status_code == 201, response.text

        response = client.post(
            f"{API}/auth/verify-email",
            json={"email": email, "code": outbox[-1][2]},
        )
        assert response.status_code == 200, response.text

        tokens = client.post(
            f"{API}/auth/login",
            json={"email": email, "password": PASSWORD},
        ).json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}
        profile = client.get(f"{API}/users/me", headers=headers).json()

        return SimpleNamespace(
            id=profile["id"],
            email=email,
            username=profile["username"],
            headers=headers,
            refresh_token=tokens["refresh_token"],
        )

    return make
