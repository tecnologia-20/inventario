"""Catálogos geográficos: estados (seed), municipios (cascada Estado→Municipio)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..modelos import MunicipioEntrada
from ..servicios import registro_servicio
from .deps import requiere_admin, usuario_actual

router = APIRouter(prefix="/catalogos", tags=["catalogos"])


@router.get("/estados")
def estados(_: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return {"items": registro_servicio.listar_estados()}


@router.get("/municipios")
def municipios(estado_id: Optional[int] = None, _: dict = Depends(usuario_actual)
               ) -> dict[str, Any]:
    return {"items": registro_servicio.listar_municipios(estado_id=estado_id)}


@router.post("/municipios", status_code=201)
def crear_municipio(datos: MunicipioEntrada, _: dict = Depends(requiere_admin)
                    ) -> dict[str, Any]:
    return registro_servicio.crear_municipio(datos)
