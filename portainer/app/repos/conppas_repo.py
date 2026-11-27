"""Repositorio de CONPPA (consejos) y catálogo geográfico."""
from __future__ import annotations

import sqlite3
from typing import Any


def crear_conppa(conn: sqlite3.Connection, datos: dict[str, Any]) -> int:
    cur = conn.execute(
        """INSERT INTO conppa (nombre, codigo, municipio_id)
           VALUES (:nombre, :codigo, :municipio_id)""",
        datos,
    )
    return int(cur.lastrowid)


def resolver_o_crear_conppa(conn: sqlite3.Connection, nombre: str,
                            municipio_id: int | None = None) -> int:
    """Escritura de CONPPA en formularios: el nombre escrito se resuelve
    contra el catálogo (exacto y sin distinción de mayúsculas); si no
    existe, se crea con el municipio indicado (None: sede por completar)."""
    fila = conn.execute(
        "SELECT id FROM conppa WHERE nombre = ?", (nombre,)
    ).fetchone()
    if fila is None:
        fila = conn.execute(
            "SELECT id FROM conppa WHERE nombre = ? COLLATE NOCASE ORDER BY id",
            (nombre,),
        ).fetchone()
    if fila is not None:
        return int(fila["id"])
    return crear_conppa(conn, {"nombre": nombre, "codigo": None,
                               "municipio_id": municipio_id})


def obtener_conppa(conn: sqlite3.Connection, conppa_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT c.*, gm.nombre AS municipio, ge.nombre AS estado_geo
           FROM conppa c
           LEFT JOIN geo_municipio gm ON gm.id = c.municipio_id
           LEFT JOIN geo_estado ge ON ge.id = gm.estado_id
           WHERE c.id = ?""",
        (conppa_id,),
    ).fetchone()


def listar_conppas(conn: sqlite3.Connection, q: str | None = None) -> list[sqlite3.Row]:
    if q:
        return conn.execute(
            """SELECT c.id, c.nombre, c.codigo, gm.nombre AS municipio, ge.nombre AS estado_geo
               FROM conppa c
               LEFT JOIN geo_municipio gm ON gm.id = c.municipio_id
               LEFT JOIN geo_estado ge ON ge.id = gm.estado_id
               WHERE c.nombre LIKE :q OR c.codigo LIKE :q
               ORDER BY c.nombre""",
            {"q": f"%{q.strip()}%"},
        ).fetchall()
    return conn.execute(
        """SELECT c.id, c.nombre, c.codigo, gm.nombre AS municipio, ge.nombre AS estado_geo
           FROM conppa c
           LEFT JOIN geo_municipio gm ON gm.id = c.municipio_id
           LEFT JOIN geo_estado ge ON ge.id = gm.estado_id
           ORDER BY c.nombre"""
    ).fetchall()


def motores_asociados_conppa(conn: sqlite3.Connection, conppa_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM motor WHERE conppa_id = ?", (conppa_id,)
        ).fetchone()["n"]
    )


def eliminar_conppa(conn: sqlite3.Connection, conppa_id: int) -> None:
    conn.execute("DELETE FROM conppa WHERE id = ?", (conppa_id,))


# ---------- catálogo geográfico ----------

def estados(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT id, nombre FROM geo_estado ORDER BY nombre").fetchall()


def municipios(conn: sqlite3.Connection, estado_id: int | None = None) -> list[sqlite3.Row]:
    if estado_id:
        return conn.execute(
            "SELECT id, estado_id, nombre FROM geo_municipio WHERE estado_id = ? ORDER BY nombre",
            (estado_id,),
        ).fetchall()
    return conn.execute(
        "SELECT id, estado_id, nombre FROM geo_municipio ORDER BY nombre"
    ).fetchall()


def crear_municipio(conn: sqlite3.Connection, estado_id: int, nombre: str) -> int:
    cur = conn.execute(
        "INSERT INTO geo_municipio (estado_id, nombre) VALUES (?, ?)", (estado_id, nombre)
    )
    return int(cur.lastrowid)
