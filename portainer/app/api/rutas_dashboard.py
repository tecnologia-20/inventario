"""Rutas del tablero (agregados)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from ..servicios import dashboard_servicio
from .deps import usuario_actual

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/resumen")
def resumen(_: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return dashboard_servicio.resumen()
