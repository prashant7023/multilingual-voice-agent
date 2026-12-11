"""Liveness and readiness."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from aus_shared import SIMULATED_LABEL

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(request: Request) -> dict:
    return {
        "service": "bank",
        "label": SIMULATED_LABEL,
        "database": "up" if request.app.state.db is not None else "down",
    }


@router.get("/ready")
async def ready(request: Request) -> JSONResponse:
    if request.app.state.db is None:
        return JSONResponse({"ready": False, "reason": "database unreachable"}, status_code=503)
    return JSONResponse({"ready": True})
