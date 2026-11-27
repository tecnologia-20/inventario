"""Módulos globales del sidebar y sección Modelos del Tablero (docs/02 §1.1/§2)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from ..servicios import dashboard_servicio
from .deps import usuario_actual

router = APIRouter(prefix="/tablero", tags=["tablero"])


@router.get("")
def modulos(_: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return dashboard_servicio.modulos()
