"""Server-rendered pages. Uses the service layer, never raw SQL."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Cookie, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.logging import bind, get_logger
from app.dependencies import SessionDep
from app.schemas import CarOutput
from app.services import cars as cars_service

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))
logger = get_logger("carsharing.web")


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    cars_cookie: Annotated[str | None, Cookie()] = None,
) -> HTMLResponse:
    # The cookie value is user-controlled; never log it verbatim.
    bind(has_cars_cookie=bool(cars_cookie))
    logger.info("home_viewed")
    return templates.TemplateResponse(request, "home.html")


@router.post("/search", response_class=HTMLResponse)
def search(
    request: Request,
    session: SessionDep,
    size: Annotated[str, Form()],
    doors: Annotated[int, Form()],
) -> HTMLResponse:
    cars = [
        CarOutput.model_validate(car)
        for car in cars_service.list_cars(session, size=size, doors=doors)
    ]
    return templates.TemplateResponse(
        request,
        "search_results.html",
        {"cars": cars},
    )
