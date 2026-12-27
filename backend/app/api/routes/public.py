"""Quick calculator for visitors: no session, no database and no audit events."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError

from app.core.body import content_type_of, read_limited_body
from app.core.config import get_settings
from app.core.rate_limit import PUBLIC_CALCULATOR, client_network, consume
from app.schemas.public import PublicCalculation, PublicRoom
from app.services.public import calculate_public_room

logger = logging.getLogger("calcmateriais.public")

MAX_BODY_BYTES = 64 * 1024
_MAX_REPORTED_ERRORS = 20

router = APIRouter(prefix="/api/public", tags=["public"])


def _require_public_calculator() -> None:
    """404 while turned off, like the API docs: the route does not exist for whoever is outside."""
    if not get_settings().public_calculator_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


def _limit_requests(request: Request) -> None:
    """Counted before the body is read, so that invalid requests also use up the quota."""
    consume(PUBLIC_CALCULATOR, client_network(request), "Muitos cálculos em pouco tempo. Aguarde e tente de novo.")


async def _read_room(request: Request) -> PublicRoom:
    if content_type_of(request) != "application/json":
        raise HTTPException(status_code=415, detail="Envie os dados em application/json.")
    body = await read_limited_body(request, MAX_BODY_BYTES, "Os dados do cômodo passam de 64 KB.")
    try:
        return PublicRoom.model_validate_json(body)
    except ValidationError as exc:
        # Only where and what: the default answer also returns the input and links to the library
        errors = exc.errors(include_url=False, include_context=False, include_input=False)
        raise HTTPException(status_code=422, detail=errors[:_MAX_REPORTED_ERRORS]) from None


@router.post(
    "/calculate",
    response_model=PublicCalculation,
    # In this order, and before the body
    dependencies=[Depends(_require_public_calculator), Depends(_limit_requests)],
)
def calculate(room: PublicRoom = Depends(_read_room)) -> PublicCalculation:
    try:
        return calculate_public_room(room)
    except Exception:
        logger.exception("Falha no cálculo público.")
        raise HTTPException(status_code=500, detail="Não foi possível calcular. Tente de novo.") from None
