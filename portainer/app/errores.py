"""Errores de dominio → respuesta API uniforme {codigo, mensaje, detalle}."""
from __future__ import annotations


class ErrorDominio(Exception):
    def __init__(self, codigo: str, mensaje: str, status: int,
                 detalle: list[str] | None = None) -> None:
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje
        self.status = status
        self.detalle = detalle or []

    def como_dict(self) -> dict:
        return {"codigo": self.codigo, "mensaje": self.mensaje, "detalle": self.detalle}


def no_encontrado(recurso: str) -> ErrorDominio:
    return ErrorDominio("NO_ENCONTRADO", f"{recurso} no encontrado", 404)


def validacion(detalle: list[str]) -> ErrorDominio:
    return ErrorDominio("VALIDACION", "Datos inválidos", 422, detalle)


def conflict(codigo: str, mensaje: str) -> ErrorDominio:
    return ErrorDominio(codigo, mensaje, 409)


def sin_sesion() -> ErrorDominio:
    return ErrorDominio("NO_AUTENTICADO", "Sesión inexistente o expirada", 401)


def rol_insuficiente() -> ErrorDominio:
    return ErrorDominio(
        "ROL_INSUFICIENTE", "La acción requiere rol ADMINISTRADOR", 403
    )
