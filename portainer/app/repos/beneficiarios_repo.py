"""Repositorio de beneficiarios (alta, consulta, vínculo con motores)."""
from __future__ import annotations

import sqlite3
from typing import Any

COLUMNAS_EDICION = {
    "nombre_razon_social", "cedula_rif", "tipo", "sexo", "edad",
    "conppa_id", "municipio_id", "telefono", "direccion",
}


def crear(conn: sqlite3.Connection, datos: dict[str, Any]) -> int:
    cur = conn.execute(
        """INSERT INTO beneficiario
           (nombre_razon_social, cedula_rif, tipo, sexo, edad, conppa_id,
            municipio_id, telefono, direccion)
           VALUES (:nombre_razon_social, :cedula_rif, :tipo, :sexo, :edad,
                   :conppa_id, :municipio_id, :telefono, :direccion)""",
        datos,
    )
    return int(cur.lastrowid)


def actualizar(conn: sqlite3.Connection, beneficiario_id: int, campos: dict[str, Any]) -> None:
    """Corrige los datos de un beneficiario ya dado de alta. Sólo se escriben
    las claves de `COLUMNAS_EDICION` que vengan con valor (misma convención que
    `motores_repo.actualizar`)."""
    permitidos = {k: v for k, v in campos.items() if k in COLUMNAS_EDICION and v is not None}
    if not permitidos:
        return
    seteo = ", ".join(f"{k} = :{k}" for k in permitidos)
    conn.execute(
        f"UPDATE beneficiario SET {seteo} WHERE id = :id",
        {**permitidos, "id": beneficiario_id},
    )


def obtener(conn: sqlite3.Connection, beneficiario_id: int) -> sqlite3.Row | None:
    return conn.execute(
        """SELECT b.*, c.nombre AS conppa_nombre, gm.nombre AS municipio, ge.nombre AS estado_geo
           FROM beneficiario b
           LEFT JOIN conppa c ON c.id = b.conppa_id
           JOIN geo_municipio gm ON gm.id = b.municipio_id
           JOIN geo_estado ge ON ge.id = gm.estado_id
           WHERE b.id = ?""",
        (beneficiario_id,),
    ).fetchone()


def obtener_por_cedula(conn: sqlite3.Connection, cedula_rif: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM beneficiario WHERE cedula_rif = ?", (cedula_rif,)
    ).fetchone()


def listar(
    conn: sqlite3.Connection, q: str | None = None, conppa_id: int | None = None,
    estado_id: int | None = None,
) -> list[sqlite3.Row]:
    partes: list[str] = []
    params: dict[str, Any] = {}
    if q:
        partes.append("(b.nombre_razon_social LIKE :q OR b.cedula_rif LIKE :q)")
        params["q"] = f"%{q.strip()}%"
    if conppa_id:
        partes.append("b.conppa_id = :conppa_id")
        params["conppa_id"] = conppa_id
    if estado_id:
        partes.append("ge.id = :estado_id")
        params["estado_id"] = estado_id
    where = (" WHERE " + " AND ".join(partes)) if partes else ""
    return conn.execute(
        f"""SELECT b.id, b.nombre_razon_social, b.cedula_rif, b.tipo, b.sexo,
                   b.edad, b.telefono,
                   c.nombre AS conppa_nombre, b.municipio_id, gm.nombre AS municipio,
                   ge.id AS estado_id, ge.nombre AS estado_geo
            FROM beneficiario b
            LEFT JOIN conppa c ON c.id = b.conppa_id
            JOIN geo_municipio gm ON gm.id = b.municipio_id
            JOIN geo_estado ge ON ge.id = gm.estado_id
            {where}
            ORDER BY b.nombre_razon_social""",
        params,
    ).fetchall()


def motores_asociados(conn: sqlite3.Connection, beneficiario_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) AS n FROM motor WHERE beneficiario_id = ?", (beneficiario_id,)
        ).fetchone()["n"]
    )


def eliminar(conn: sqlite3.Connection, beneficiario_id: int) -> None:
    conn.execute("DELETE FROM beneficiario WHERE id = ?", (beneficiario_id,))
