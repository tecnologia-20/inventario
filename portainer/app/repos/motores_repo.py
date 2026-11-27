"""Repositorio de motores: lectura desde v_motor, escritura sobre motor.

`condiciones()` es la fuente única de filtros: la usan el listado del tablero
y los agregados de los reportes (docs/06 §5: cifras idénticas).
"""
from __future__ import annotations

import sqlite3
from typing import Any

COLUMNAS_ORDEN = {
    "serial": "serial",
    "modelo": "modelo",
    "estado": "estado",
    "ubicacion": "ubicacion_fisica",
    "fecha_entrada": "fecha_entrada",
    "fecha_salida": "fecha_salida",
    "beneficiario": "beneficiario_nombre",
}
COLUMNAS_EDICION = {"modelo", "cantidad", "fecha_compra", "fecha_entrada", "pata", "notas"}
COLUMNAS_CONTEO = {"estado", "ubicacion_fisica", "modelo"}
CAMPOS_FECHA = ("fecha_entrada", "fecha_salida", "fecha_compra")


def condiciones(
    filtros: dict[str, Any], campo_fecha: str = "fecha_entrada"
) -> tuple[str, dict[str, Any]]:
    if campo_fecha not in CAMPOS_FECHA:
        raise ValueError(f"campo de fecha no permitido: {campo_fecha}")
    partes: list[str] = []
    params: dict[str, Any] = {}
    exactas = {
        "estado": "estado",
        "ubicacion": "ubicacion_fisica",
        "modelo": "modelo",
        "conppa_id": "conppa_id",
        "beneficiario_id": "beneficiario_id",
        "estado_geo": "estado_geo",
        "municipio": "municipio",
        "numero_acta": "numero_acta",
    }
    for clave, columna in exactas.items():
        valor = filtros.get(clave)
        if valor not in (None, ""):
            partes.append(f"{columna} = :{clave}")
            params[clave] = valor
    # Rangos de fecha: los genéricos usan `campo_fecha` (entrada en el listado,
    # salida en el reporte de entregas); los explícitos apuntan a su columna (v3).
    rangos = (
        ("fecha_desde", "fecha_hasta", campo_fecha),
        ("fecha_compra_desde", "fecha_compra_hasta", "fecha_compra"),
        ("fecha_salida_desde", "fecha_salida_hasta", "fecha_salida"),
    )
    for desde, hasta, columna in rangos:
        if filtros.get(desde):
            partes.append(f"{columna} >= :{desde}")
            params[desde] = filtros[desde]
        if filtros.get(hasta):
            partes.append(f"{columna} <= :{hasta}")
            params[hasta] = filtros[hasta]
    # Búsqueda parcial (Inventario v5: `serial`; filtros del sidebar: nombre/cédula)
    for clave in ("serial", "beneficiario_nombre", "beneficiario_cedula"):
        valor = filtros.get(clave)
        if valor not in (None, ""):
            partes.append(f"{clave} LIKE :{clave}")
            params[clave] = f"%{str(valor).strip()}%"
    # Buscador único del sidebar (FASE 9): un texto que filtra por nombre O cédula.
    if filtros.get("beneficiario_texto") not in (None, ""):
        partes.append(
            "(beneficiario_nombre LIKE :beneficiario_texto "
            "OR beneficiario_cedula LIKE :beneficiario_texto)"
        )
        params["beneficiario_texto"] = f"%{str(filtros['beneficiario_texto']).strip()}%"
    if filtros.get("q"):
        partes.append(
            "(serial LIKE :q OR modelo LIKE :q OR beneficiario_nombre LIKE :q "
            "OR beneficiario_cedula LIKE :q OR conppa_nombre LIKE :q OR numero_acta LIKE :q)"
        )
        params["q"] = f"%{str(filtros['q']).strip()}%"
    where = (" WHERE " + " AND ".join(partes)) if partes else ""
    return where, params


def listar(
    conn: sqlite3.Connection,
    filtros: dict[str, Any],
    orden: str = "serial",
    direccion: str = "ASC",
    pagina: int = 1,
    por_pagina: int = 25,
) -> tuple[list[sqlite3.Row], int]:
    where, params = condiciones(filtros)
    total = conn.execute(f"SELECT COUNT(*) AS n FROM v_motor{where}", params).fetchone()["n"]
    columna = COLUMNAS_ORDEN.get(orden, "serial")
    dir_ = "DESC" if str(direccion).upper() == "DESC" else "ASC"
    filas = conn.execute(
        f"SELECT * FROM v_motor{where} ORDER BY {columna} {dir_} LIMIT :limit OFFSET :offset",
        {**params, "limit": por_pagina, "offset": max(pagina - 1, 0) * por_pagina},
    ).fetchall()
    return filas, int(total)


def obtener(conn: sqlite3.Connection, serial: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM v_motor WHERE serial = ?", (serial,)).fetchone()


def obtener_registro(conn: sqlite3.Connection, serial: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM motor WHERE serial = ?", (serial,)).fetchone()


def insertar(conn: sqlite3.Connection, datos: dict[str, Any]) -> None:
    conn.execute(
        """INSERT INTO motor (serial, modelo, cantidad, fecha_compra, fecha_entrada,
                              ubicacion_fisica, pata, notas)
           VALUES (:serial, :modelo, :cantidad, :fecha_compra, :fecha_entrada,
                   :ubicacion_fisica, :pata, :notas)""",
        datos,
    )


def actualizar(conn: sqlite3.Connection, serial: str, campos: dict[str, Any]) -> None:
    permitidos = {k: v for k, v in campos.items() if k in COLUMNAS_EDICION and v is not None}
    if not permitidos:
        return
    seteo = ", ".join(f"{k} = :{k}" for k in permitidos)
    conn.execute(
        f"UPDATE motor SET {seteo}, actualizado_en = datetime('now','localtime') WHERE serial = :serial",
        {**permitidos, "serial": serial},
    )


def eliminar(conn: sqlite3.Connection, serial: str) -> None:
    conn.execute("DELETE FROM motor WHERE serial = ?", (serial,))


def contar_grupo(conn: sqlite3.Connection, columna: str) -> list[sqlite3.Row]:
    if columna not in COLUMNAS_CONTEO:
        raise ValueError(f"columna de conteo no permitida: {columna}")
    return conn.execute(
        f"SELECT {columna} AS valor, COUNT(*) AS n FROM motor GROUP BY {columna} ORDER BY n DESC"
    ).fetchall()


def contar_por_ubicacion(conn: sqlite3.Connection) -> dict[str, int]:
    filas = conn.execute(
        "SELECT ubicacion_fisica AS valor, COUNT(*) AS n FROM motor GROUP BY ubicacion_fisica"
    ).fetchall()
    return {f["valor"]: f["n"] for f in filas}


def contar_por_estado(conn: sqlite3.Connection) -> dict[str, int]:
    filas = conn.execute(
        "SELECT estado AS valor, COUNT(*) AS n FROM motor GROUP BY estado"
    ).fetchall()
    return {f["valor"]: f["n"] for f in filas}
