"""Autenticación, sesiones y gestión de usuarios (docs/05 — R13–R17)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from typing import Any

from .. import db, seguridad
from ..errores import ErrorDominio, conflict, no_encontrado, validacion
from ..modelos import CambiarPasswordEntrada, LoginEntrada, UsuarioActualizar, UsuarioEntrada
from ..repos import usuarios_repo

DURACION_HORAS = 8
_FORMATO = "%Y-%m-%d %H:%M:%S"


def _ahora() -> str:
    return datetime.now().strftime(_FORMATO)


def _seguro(fila: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    datos = dict(fila)
    datos.pop("hash_password", None)
    return datos


# autenticación ------------------------------------------------------------

def login(datos: LoginEntrada, ip: str | None = None) -> str:
    with db.transaccion() as conn:
        usuarios_repo.purgar_sesiones_expiradas(conn)
        usuario = usuarios_repo.obtener_por_cuenta(conn, datos.usuario)
        if usuario is None or not seguridad.verificar_password(
            datos.password, usuario["hash_password"]
        ):
            # R13: respuesta genérica — no revela si la cuenta existe
            raise ErrorDominio("CREDENCIALES_INVALIDAS", "Usuario o contraseña incorrectos", 401)
        if not usuario["activo"]:
            raise ErrorDominio("USUARIO_INACTIVO", "Cuenta desactivada; contacte al administrador", 403)
        token = seguridad.nuevo_token_sesion()
        expira_en = (datetime.now() + timedelta(hours=DURACION_HORAS)).strftime(_FORMATO)
        usuarios_repo.crear_sesion(conn, seguridad.hash_token(token), int(usuario["id"]), expira_en, ip)
        usuarios_repo.actualizar(conn, int(usuario["id"]), {"ultimo_acceso": _ahora()})
        return token


def usuario_de_token(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    with db.transaccion() as conn:
        token_hash = seguridad.hash_token(token)
        sesion = usuarios_repo.obtener_sesion(conn, token_hash)
        if sesion is None:
            return None
        if sesion["expira_en"] < _ahora():
            usuarios_repo.cerrar_sesion(conn, token_hash)
            return None
        if not sesion["activo"]:
            return None
        return {
            "id": sesion["usuario_id"],
            "usuario": sesion["usuario"],
            "nombre_completo": sesion["nombre_completo"],
            "rol": sesion["rol"],
            "debe_cambiar_pwd": bool(sesion["debe_cambiar_pwd"]),
        }


def logout(token: str | None) -> None:
    if not token:
        return
    with db.transaccion() as conn:
        usuarios_repo.cerrar_sesion(conn, seguridad.hash_token(token))


def cambiar_password(datos: CambiarPasswordEntrada, usuario_id: int) -> None:
    with db.transaccion() as conn:
        usuario = usuarios_repo.obtener(conn, usuario_id)
        if usuario is None:
            raise no_encontrado("Usuario")
        if not seguridad.verificar_password(datos.password_actual, usuario["hash_password"]):
            raise ErrorDominio(
                "PASSWORD_ACTUAL_INVALIDA", "La contraseña actual no coincide", 409
            )
        if datos.password_nuevo == datos.password_actual:
            raise validacion(["la contraseña nueva debe ser distinta a la actual"])
        usuarios_repo.actualizar(conn, usuario_id, {
            "hash_password": seguridad.hash_password(datos.password_nuevo),
            "debe_cambiar_pwd": 0,
        })
        # R17: destruye todas las sesiones del usuario al cambiar la clave
        conn.execute("DELETE FROM sesion WHERE usuario_id = ?", (usuario_id,))


# gestión de usuarios (ADMIN) ----------------------------------------------

def crear_usuario(datos: UsuarioEntrada) -> dict[str, Any]:
    with db.transaccion() as conn:
        if usuarios_repo.obtener_por_cuenta(conn, datos.usuario) is not None:
            raise conflict("USUARIO_EXISTENTE", f"La cuenta '{datos.usuario}' ya existe")
        usuario_id = usuarios_repo.crear(conn, {
            "usuario": datos.usuario,
            "nombre_completo": datos.nombre_completo.strip(),
            "hash_password": seguridad.hash_password(datos.password),
            "rol": datos.rol,
            "activo": 1,
            "debe_cambiar_pwd": 0,
        })
        return _seguro(usuarios_repo.obtener(conn, usuario_id))


def listar_usuarios() -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        return [_seguro(f) for f in usuarios_repo.listar(conn)]
    finally:
        conn.close()


def actualizar_usuario(usuario_id: int, datos: UsuarioActualizar) -> dict[str, Any]:
    campos = datos.model_dump(exclude_unset=True)
    with db.transaccion() as conn:
        usuario = usuarios_repo.obtener(conn, usuario_id)
        if usuario is None:
            raise no_encontrado("Usuario")
        # R15: el último ADMIN activo no se degrada ni se desactiva
        degradado = campos.get("rol") == "OPERADOR" or campos.get("activo") is False
        if usuario["rol"] == "ADMIN" and usuario["activo"] and degradado:
            if usuarios_repo.contar_admins_activos(conn, excluir_id=usuario_id) == 0:
                raise conflict(
                    "ULTIMO_ADMIN",
                    "No se puede desactivar ni degradar al último ADMINISTRADOR activo",
                )
        if campos.get("password"):
            campos["hash_password"] = seguridad.hash_password(campos.pop("password"))
            campos["debe_cambiar_pwd"] = 1
        else:
            campos.pop("password", None)
        usuarios_repo.actualizar(conn, usuario_id, campos)
        if "hash_password" in campos:
            # clave cambiada/reset: destruye todas las sesiones abiertas del usuario
            conn.execute("DELETE FROM sesion WHERE usuario_id = ?", (usuario_id,))
        return _seguro(usuarios_repo.obtener(conn, usuario_id))


def restablecer_password(usuario_id: int, password_temporal: str) -> dict[str, Any]:
    """El ADMIN fija una clave temporal; la sesión queda invalidada y el usuario
    debe cambiarla en el próximo ingreso (R17)."""
    if len(password_temporal) < 8:
        raise validacion(["la contraseña temporal requiere mínimo 8 caracteres"])
    return actualizar_usuario(usuario_id, UsuarioActualizar(password=password_temporal))
