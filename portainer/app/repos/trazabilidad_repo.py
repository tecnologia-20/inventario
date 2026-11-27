"""Bitácora de trazabilidad: escritura inmutable e historial por serial."""
from __future__ import annotations

import sqlite3
from typing import Any


def registrar(
    conn: sqlite3.Connection,
    *,
    serial: str,
    tipo: str,
    estado_anterior: str | None,
    estado_nuevo: str,
    ubicacion_anterior: str | None,
    ubicacion_nueva: str,
    beneficiario_id: int | None = None,
    conppa_id: int | None = None,
    acta_id: int | None = None,
    motivo: str | None = None,
    actor: str | None = None,
) -> int:
    cur = conn.execute(
        """INSERT INTO evento_trazabilidad
           (serial, tipo, estado_anterior, estado_nuevo, ubicacion_anterior, ubicacion_nueva,
            beneficiario_id, conppa_id, acta_id, motivo, actor)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            serial, tipo, estado_anterior, estado_nuevo, ubicacion_anterior, ubicacion_nueva,
            beneficiario_id, conppa_id, acta_id, motivo, actor,
        ),
    )
    return int(cur.lastrowid)


def historial(conn: sqlite3.Connection, serial: str) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT t.*, b.nombre_razon_social AS beneficiario_nombre, c.nombre AS conppa_nombre
           FROM evento_trazabilidad t
           LEFT JOIN beneficiario b ON b.id = t.beneficiario_id
           LEFT JOIN conppa c ON c.id = t.conppa_id
           WHERE t.serial = ?
           ORDER BY t.fecha_hora DESC, t.id DESC""",
        (serial,),
    ).fetchall()


def ultimo(conn: sqlite3.Connection, serial: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM evento_trazabilidad WHERE serial = ? ORDER BY id DESC LIMIT 1",
        (serial,),
    ).fetchone()
