"""Rutas de autenticación: login, logout, sesión y cambio de contraseña."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response

from ..modelos import CambiarPasswordEntrada, LoginEntrada
from ..servicios import auth_servicio
from .deps import COOKIE_SESION, usuario_actual

router = APIRouter(prefix="/auth", tags=["auth"])

_COOKIE = dict(httponly=True, samesite="lax", path="/")


@router.post("/login")
def login(datos: LoginEntrada, request: Request, response: Response
          ) -> dict[str, Any]:
    token = auth_servicio.login(
        datos, ip=request.client.host if request.client else None
    )
    response.set_cookie(
        COOKIE_SESION, token, max_age=8 * 3600,
        secure=request.url.scheme == "https", **_COOKIE,
    )
    return {"ok": True, "usuario": auth_servicio.usuario_de_token(token)}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, Any]:
    auth_servicio.logout(request.cookies.get(COOKIE_SESION))
    response.delete_cookie(COOKIE_SESION, path="/")
    return {"ok": True}


@router.get("/sesion")
def sesion(usuario: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return usuario


@router.post("/cambiar-password")
def cambiar_password(
    datos: CambiarPasswordEntrada,
    response: Response,
    usuario: dict = Depends(usuario_actual),
) -> dict[str, Any]:
    auth_servicio.cambiar_password(datos, usuario["id"])
    response.delete_cookie(COOKIE_SESION, path="/")
    return {"ok": True, "mensaje": "Contraseña actualizada. Inicie sesión nuevamente."}
