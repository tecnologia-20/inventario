"""Rutas de beneficiarios: lectura (ambos roles) y alta/baja (ADMIN)."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends

from ..modelos import BeneficiarioEntrada
from ..servicios import registro_servicio
from .deps import requiere_admin, usuario_actual

router = APIRouter(prefix="/beneficiarios", tags=["beneficiarios"])


@router.get("")
def listar(q: Optional[str] = None, conppa_id: Optional[int] = None,
           estado_id: Optional[int] = None,
           _: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return {"items": registro_servicio.listar_beneficiarios(
        q=q, conppa_id=conppa_id, estado_id=estado_id)}


@router.get("/{beneficiario_id}")
def obtener(beneficiario_id: int, _: dict = Depends(usuario_actual)
            ) -> dict[str, Any]:
    return registro_servicio.obtener_beneficiario(beneficiario_id)


@router.post("", status_code=201)
def crear(datos: BeneficiarioEntrada, _: dict = Depends(requiere_admin)
          ) -> dict[str, Any]:
    return registro_servicio.crear_beneficiario(datos)


@router.delete("/{beneficiario_id}")
def eliminar(beneficiario_id: int, _: dict = Depends(requiere_admin)
             ) -> dict[str, Any]:
    return registro_servicio.eliminar_beneficiario(beneficiario_id)
