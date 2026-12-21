"""SQLModel table models (Rule 01).

Only persistence shapes live here. HTTP request/response shapes are Pydantic
models under :mod:`app.schemas`.

Definition order matters: ``Trip`` is declared before ``Car`` so the resolved
``list[Trip]`` annotation is available when ``Car`` is built. ``Car`` is
referenced from ``Trip`` as a string forward reference.
"""

from sqlmodel import Field, Relationship, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str = ""


class Trip(SQLModel, table=True):
    __tablename__ = "trip"

    id: int | None = Field(default=None, primary_key=True)
    start: int
    end: int
    description: str
    car_id: int = Field(foreign_key="car.id")
    car: "Car" = Relationship(back_populates="trips")


class Car(SQLModel, table=True):
    __tablename__ = "car"

    id: int | None = Field(default=None, primary_key=True)
    size: str
    fuel: str | None = "electric"
    doors: int
    transmission: str | None = "auto"
    trips: list[Trip] = Relationship(back_populates="car")
