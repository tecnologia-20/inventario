"""Repositorio de actas de entrega."""
from __future__ import annotations

import sqlite3
from typing import Any


def crear(conn: sqlite3.Connection, datos: dict[str, Any]) -> int:
    cur = conn.execute(
        """INSERT INTO acta_entrega (numero_acta, fecha_acta, lugar, recibido_por, observaciones)
           VALUES (:numero_acta, :fecha_acta, :lugar, :recibido_por, :observaciones)""",
        datos,
    )
    return int(cur.lastrowid)


def obtener(conn: sqlite3.Connection, acta_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM acta_entrega WHERE id = ?", (acta_id,)).fetchone()


def obtener_por_numero(conn: sqlite3.Connection, numero_acta: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM acta_entrega WHERE numero_acta = ?", (numero_acta,)
    ).fetchone()


def motores_del_acta(conn: sqlite3.Connection, acta_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT serial, modelo, estado, beneficiario_id, conppa_id FROM motor "
        "WHERE acta_id = ? ORDER BY serial",
        (acta_id,),
    ).fetchall()


def eliminar(conn: sqlite3.Connection, acta_id: int) -> None:
    conn.execute("DELETE FROM acta_entrega WHERE id = ?", (acta_id,))
