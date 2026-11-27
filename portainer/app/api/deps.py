"""Dependencias de sesión y autorización (docs/05 — R13/R14/R17)."""
from __future__ import annotations

from typing import Any

from fastapi import Request

from ..errores import rol_insuficiente, sin_sesion
from ..servicios import auth_servicio

COOKIE_SESION = "sesion_id"


def usuario_opcional(request: Request) -> dict[str, Any] | None:
    return auth_servicio.usuario_de_token(request.cookies.get(COOKIE_SESION))


def usuario_actual(request: Request) -> dict[str, Any]:
    usuario = usuario_opcional(request)
    if usuario is None:
        raise sin_sesion()
    return usuario


def requiere_admin(request: Request) -> dict[str, Any]:
    """Única puerta de mutaciones: OPERADOR recibe 403 ROL_INSUFICIENTE (R14)."""
    usuario = usuario_actual(request)
    if usuario["rol"] != "ADMIN":
        raise rol_insuficiente()
    return usuario
