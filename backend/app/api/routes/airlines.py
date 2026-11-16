"""Supported airlines, read from the model's feature schema (never hard-coded)."""

from __future__ import annotations

from fastapi import APIRouter, Request

from backend.app.schemas.response import AirlinesResponse

router = APIRouter(prefix="/airlines", tags=["catalog"])


@router.get(
    "",
    response_model=AirlinesResponse,
    summary="List supported airlines",
    description="Airlines present in the training schema; other carriers are rejected at "
    "prediction time.",
)
async def list_airlines(request: Request) -> AirlinesResponse:
    catalog = request.app.state.model_service.catalog()
    airlines = sorted(catalog["airlines"])
    return AirlinesResponse(count=len(airlines), airlines=airlines)
