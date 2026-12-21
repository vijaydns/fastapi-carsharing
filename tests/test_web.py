"""Server-rendered pages (parity contract §6)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import TEST_PASSWORD, TEST_USERNAME


def test_home_page_renders(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Welcome" in response.text


def test_home_sets_hardened_cookie(client: TestClient) -> None:
    response = client.get("/")
    cookie_header = response.headers["set-cookie"]
    assert "cars_cookie=" in cookie_header
    assert "HttpOnly" in cookie_header
    assert "SameSite=lax" in cookie_header.lower() or "samesite=lax" in cookie_header.lower()


def test_home_does_not_log_cookie_value(client: TestClient, capsys) -> None:
    secret_value = "super-secret-cookie-value"
    client.get("/", cookies={"cars_cookie": secret_value})
    captured = capsys.readouterr()
    assert secret_value not in captured.out
    assert secret_value not in captured.err


def test_search_renders_matching_cars(client: TestClient, auth_headers: dict[str, str]) -> None:
    client.post(
        "/api/cars/",
        json={"doors": 7, "size": "xxl"},
        headers=auth_headers,
    )

    response = client.post("/search", data={"size": "xxl", "doors": "5"})
    assert response.status_code == 200
    assert "xxl" in response.text


def test_auth_me_requires_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401


def test_login_then_me(client: TestClient) -> None:
    token = client.post(
        "/auth/token",
        data={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    ).json()["access_token"]
    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
