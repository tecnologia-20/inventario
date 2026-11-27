"""Gestión de usuarios: exclusiva ADMIN (docs/05 — R15/R17)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..modelos import UsuarioActualizar, UsuarioEntrada
from ..servicios import auth_servicio
from .deps import requiere_admin

router = APIRouter(prefix="/usuarios", tags=["usuarios"])


class RestablecerEntrada(BaseModel):
    password_temporal: str = Field(min_length=8, max_length=128)


@router.get("")
def listar(_: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return {"items": auth_servicio.listar_usuarios()}


@router.post("", status_code=201)
def crear(datos: UsuarioEntrada, _: dict = Depends(requiere_admin)
          ) -> dict[str, Any]:
    return auth_servicio.crear_usuario(datos)


@router.put("/{usuario_id}")
def actualizar(usuario_id: int, datos: UsuarioActualizar,
               _: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return auth_servicio.actualizar_usuario(usuario_id, datos)


@router.post("/{usuario_id}/restablecer")
def restablecer(usuario_id: int, datos: RestablecerEntrada,
                 _: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return auth_servicio.restablecer_password(usuario_id, datos.password_temporal)
