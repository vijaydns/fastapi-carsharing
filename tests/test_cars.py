"""Car and trip endpoint behavior (parity contract §6 of the blueprint)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Car


def _add_car(session: Session, size: str = "m", doors: int = 5) -> Car:
    car = Car(size=size, doors=doors, fuel="electric", transmission="auto")
    session.add(car)
    session.commit()
    session.refresh(car)
    return car


def test_list_cars_returns_empty_list(client: TestClient) -> None:
    response = client.get("/api/cars/")
    assert response.status_code == 200
    assert response.json() == []


def test_list_cars_includes_expected_fields(client: TestClient, session: Session) -> None:
    _add_car(session, size="xxl", doors=7)

    response = client.get("/api/cars/")
    assert response.status_code == 200
    cars = response.json()
    assert len(cars) == 1
    assert cars[0]["doors"] == 7
    assert cars[0]["size"] == "xxl"


def test_list_cars_filters_by_size_and_doors(client: TestClient, session: Session) -> None:
    _add_car(session, size="s", doors=2)
    _add_car(session, size="xl", doors=6)

    by_size = client.get("/api/cars/", params={"size": "xl"})
    assert [car["size"] for car in by_size.json()] == ["xl"]

    by_doors = client.get("/api/cars/", params={"doors": 5})
    assert [car["doors"] for car in by_doors.json()] == [6]


def test_get_car_by_id(client: TestClient, session: Session) -> None:
    car = _add_car(session)
    response = client.get(f"/api/cars/{car.id}")
    assert response.status_code == 200
    assert response.json()["id"] == car.id


def test_get_missing_car_returns_404_with_legacy_message(client: TestClient) -> None:
    response = client.get("/api/cars/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "No car with id=999."


def test_add_car_requires_authentication(client: TestClient) -> None:
    response = client.post("/api/cars/", json={"doors": 7, "size": "xxl"})
    assert response.status_code == 401


def test_add_car_with_valid_token(client: TestClient, auth_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/cars/",
        json={"doors": 7, "size": "xxl"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["doors"] == 7
    assert body["size"] == "xxl"
    assert isinstance(body["id"], int)


def test_update_car(client: TestClient, session: Session, auth_headers: dict[str, str]) -> None:
    car = _add_car(session)
    response = client.put(
        f"/api/cars/{car.id}",
        json={"size": "l", "doors": 3, "fuel": "petrol", "transmission": "manual"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["size"] == "l"
    assert response.json()["doors"] == 3


def test_delete_car_returns_204(
    client: TestClient, session: Session, auth_headers: dict[str, str]
) -> None:
    car = _add_car(session)
    response = client.delete(f"/api/cars/{car.id}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get(f"/api/cars/{car.id}").status_code == 404


def test_add_trip(client: TestClient, session: Session) -> None:
    car = _add_car(session)
    response = client.post(
        f"/api/cars/{car.id}/trips",
        json={"start": 10, "end": 20, "description": "Commute"},
    )
    assert response.status_code == 200
    assert response.json()["car_id"] == car.id


def test_bad_trip_preserves_legacy_422_body(client: TestClient, session: Session) -> None:
    car = _add_car(session)
    response = client.post(
        f"/api/cars/{car.id}/trips",
        json={"start": 20, "end": 10, "description": "Backwards"},
    )
    assert response.status_code == 422
    assert response.json() == {"message": "Bad Trip"}


def test_add_trip_to_missing_car_reports_the_requested_id(client: TestClient) -> None:
    """Regression: the legacy code reported the builtin ``id`` instead of ``car_id``."""
    response = client.post(
        "/api/cars/4242/trips",
        json={"start": 1, "end": 2, "description": "Ghost"},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "No car with id=4242."
