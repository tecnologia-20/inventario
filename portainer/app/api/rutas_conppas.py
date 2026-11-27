"""Rutas de CONPPA: lectura (ambos roles) y alta/baja (ADMIN)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..modelos import ConppaEntrada
from ..servicios import registro_servicio
from .deps import requiere_admin, usuario_actual

router = APIRouter(prefix="/conppas", tags=["conppas"])


@router.get("")
def listar(q: Optional[str] = None, _: dict = Depends(usuario_actual)
           ) -> dict[str, Any]:
    return {"items": registro_servicio.listar_conppas(q=q)}


@router.get("/{conppa_id}")
def obtener(conppa_id: int, _: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return registro_servicio.obtener_conppa(conppa_id)


@router.post("", status_code=201)
def crear(datos: ConppaEntrada, _: dict = Depends(requiere_admin)
          ) -> dict[str, Any]:
    return registro_servicio.crear_conppa(datos)


@router.delete("/{conppa_id}")
def eliminar(conppa_id: int, _: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return registro_servicio.eliminar_conppa(conppa_id)
