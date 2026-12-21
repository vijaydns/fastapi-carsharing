"""Authentication hardening (Rule 01 + blueprint §5 Phase 5)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from tests.conftest import TEST_PASSWORD, TEST_USERNAME


def test_password_hash_round_trip() -> None:
    hashed = hash_password("hunter2")
    assert hashed != "hunter2"
    assert verify_password("hunter2", hashed)
    assert not verify_password("wrong", hashed)


def test_verify_rejects_malformed_hash() -> None:
    assert not verify_password("anything", "not-a-real-hash")


def test_login_returns_a_jwt_not_the_username(client: TestClient) -> None:
    response = client.post(
        "/auth/token",
        data={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    # The legacy implementation returned the raw username as the token.
    assert token != TEST_USERNAME
    assert token.count(".") == 2


def test_login_with_wrong_password_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/auth/token",
        data={"username": TEST_USERNAME, "password": "wrong"},
    )
    assert response.status_code == 400


def test_username_as_bearer_token_is_rejected(client: TestClient) -> None:
    """Regression: impersonating a user by sending their username must fail."""
    response = client.post(
        "/api/cars/",
        json={"doors": 4, "size": "m"},
        headers={"Authorization": f"Bearer {TEST_USERNAME}"},
    )
    assert response.status_code == 401


def test_expired_token_is_rejected(client: TestClient, settings: Settings) -> None:
    now = datetime.now(UTC)
    expired = jwt.encode(
        {"sub": TEST_USERNAME, "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_token_signed_with_other_secret_is_rejected(client: TestClient) -> None:
    forged = jwt.encode(
        {"sub": TEST_USERNAME, "exp": datetime.now(UTC) + timedelta(hours=1)},
        "not-the-real-secret-but-long-enough",
        algorithm="HS256",
    )
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_me_returns_current_user(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.get("/auth/me", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["username"] == TEST_USERNAME
