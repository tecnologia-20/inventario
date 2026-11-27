"""Repositorio de usuarios y sesiones (docs/05)."""
from __future__ import annotations

import sqlite3
from typing import Any

COLUMNAS_USUARIO = {"nombre_completo", "rol", "activo", "hash_password", "debe_cambiar_pwd", "ultimo_acceso"}


def crear(conn: sqlite3.Connection, datos: dict[str, Any]) -> int:
    cur = conn.execute(
        """INSERT INTO usuario (usuario, nombre_completo, hash_password, rol, activo, debe_cambiar_pwd)
           VALUES (:usuario, :nombre_completo, :hash_password, :rol, :activo, :debe_cambiar_pwd)""",
        datos,
    )
    return int(cur.lastrowid)


def obtener(conn: sqlite3.Connection, usuario_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM usuario WHERE id = ?", (usuario_id,)).fetchone()


def obtener_por_cuenta(conn: sqlite3.Connection, cuenta: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM usuario WHERE usuario = ?", (cuenta.strip().lower(),)
    ).fetchone()


def listar(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT id, usuario, nombre_completo, rol, activo, debe_cambiar_pwd, ultimo_acceso, creado_en
           FROM usuario ORDER BY usuario"""
    ).fetchall()


def actualizar(conn: sqlite3.Connection, usuario_id: int, campos: dict[str, Any]) -> None:
    permitidos = {k: v for k, v in campos.items() if k in COLUMNAS_USUARIO and v is not None}
    if not permitidos:
        return
    seteo = ", ".join(f"{k} = :{k}" for k in permitidos)
    conn.execute(
        f"UPDATE usuario SET {seteo}, actualizado_en = datetime('now','localtime') WHERE id = :id",
        {**permitidos, "id": usuario_id},
    )


def contar_admins_activos(conn: sqlite3.Connection, excluir_id: int | None = None) -> int:
    if excluir_id:
        fila = conn.execute(
            "SELECT COUNT(*) AS n FROM usuario WHERE rol='ADMIN' AND activo=1 AND id <> ?",
            (excluir_id,),
        ).fetchone()
    else:
        fila = conn.execute("SELECT COUNT(*) AS n FROM usuario WHERE rol='ADMIN' AND activo=1").fetchone()
    return int(fila["n"])


# ---------- sesiones ----------

def crear_sesion(
    conn: sqlite3.Connection, token_hash: str, usuario_id: int, expira_en: str, ip: str | None
) -> None:
    conn.execute(
        "INSERT INTO sesion (token_hash, usuario_id, expira_en, ip) VALUES (?, ?, ?, ?)",
        (token_hash, usuario_id, expira_en, ip),
    )


def obtener_sesion(conn: sqlite3.Connection, token_hash: str) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT s.token_hash, s.expira_en, s.usuario_id,
                  u.usuario, u.nombre_completo, u.rol, u.activo, u.debe_cambiar_pwd
           FROM sesion s JOIN usuario u ON u.id = s.usuario_id
           WHERE s.token_hash = ?""",
        (token_hash,),
    ).fetchone()


def cerrar_sesion(conn: sqlite3.Connection, token_hash: str) -> None:
    conn.execute("DELETE FROM sesion WHERE token_hash = ?", (token_hash,))


def purgar_sesiones_expiradas(conn: sqlite3.Connection) -> int:
    cur = conn.execute(
        "DELETE FROM sesion WHERE expira_en < datetime('now','localtime')"
    )
    return int(cur.rowcount)
