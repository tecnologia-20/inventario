"""Datos y agregados de los reportes R1/R2 — TODO en SQL (docs/06 §3/§5).

Fuente única: `motores_repo.condiciones()` (mismos filtros que el tablero),
de modo que la cifra de un gráfico y la de su tabla son idénticas.
"""
from __future__ import annotations

import csv
import io
import sqlite3
from datetime import datetime
from typing import Any

from .. import db
from ..errores import no_encontrado
from ..repos import motores_repo

ETIQUETAS = {
    "fecha_desde": "fecha desde", "fecha_hasta": "fecha hasta",
    "fecha_compra_desde": "compra desde", "fecha_compra_hasta": "compra hasta",
    "fecha_salida_desde": "salida desde", "fecha_salida_hasta": "salida hasta",
    "estado": "estado", "ubicacion": "ubicación", "modelo": "modelo",
    "conppa_id": "CONPPA id", "beneficiario_id": "beneficiario id",
    "beneficiario_nombre": "beneficiario", "beneficiario_cedula": "cédula",
    "beneficiario_texto": "nombre o cédula",
    "estado_geo": "estado geográfico", "municipio": "municipio",
    "numero_acta": "acta", "q": "búsqueda",
}


def _limpiar(filtros: dict[str, Any] | None) -> dict[str, Any]:
    return {k: v for k, v in (filtros or {}).items() if v not in (None, "")}


def _texto_filtros(filtros: dict[str, Any]) -> str:
    if not filtros:
        return "(ninguno)"
    return " · ".join(
        f"{ETIQUETAS.get(k, k)} = {filtros[k]}" for k in filtros
    )


def _grupo(conn: sqlite3.Connection, where: str, params: dict, columna: str) -> list[dict]:
    filas = conn.execute(
        f"SELECT {columna} AS valor, COUNT(*) AS n FROM v_motor{where} "
        f"GROUP BY {columna} ORDER BY n DESC, valor",
        params,
    ).fetchall()
    return [dict(f) for f in filas]


def _base(datos: dict[str, Any], tipo: str, filtros: dict, usuario: str) -> dict[str, Any]:
    datos.update({
        "tipo": tipo,
        "filtros": filtros,
        "filtros_texto": _texto_filtros(filtros),
        "usuario": usuario,
        "generado": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })
    return datos


# --------------------------------------------------------------------- R1

def inventario(filtros: dict[str, Any], usuario: str) -> dict[str, Any]:
    f = _limpiar(filtros)
    conn = db.conectar()
    try:
        where, params = motores_repo.condiciones(f)
        items = [
            dict(fila) for fila in conn.execute(
                f"SELECT * FROM v_motor{where} ORDER BY serial", params
            )
        ]
        return _base({
            "items": items,
            "registros": len(items),
            "subtotales_estado": _grupo(conn, where, params, "estado"),
            "subtotales_ubicacion": _grupo(conn, where, params, "ubicacion_fisica"),
        }, "Inventario de motores (datos exactos)", f, usuario)
    finally:
        conn.close()


# --------------------------------------------------------------------- R2

def entregas(filtros: dict[str, Any], usuario: str) -> dict[str, Any]:
    """Estadísticas de entregas. El rango de fechas aplica a fecha_salida."""
    f = _limpiar(filtros)
    conn = db.conectar()
    try:
        where, params = motores_repo.condiciones(f, campo_fecha="fecha_salida")
        where_ent = f"{where} AND estado = 'ENTREGADO'" if where else " WHERE estado = 'ENTREGADO'"

        def filas(sql_where: str, sql: str) -> list[dict]:
            return [dict(f) for f in conn.execute(sql + sql_where, params)]

        detalle = filas(
            where_ent,
            "SELECT * FROM v_motor",
        )
        datos = {
            "detalle": detalle,
            "registros": len(detalle),
            "contexto_total": conn.execute(
                f"SELECT COUNT(*) AS n FROM v_motor{where}", params
            ).fetchone()["n"],
            # Nota: filas() concatena sql_where al final; en los GROUP BY el
            # WHERE se inserta por f-string antes del GROUP BY (sql_where="").
            "por_mes": filas("", (
                f"SELECT substr(fecha_salida, 1, 7) AS valor, COUNT(*) AS n "
                f"FROM v_motor{where_ent} GROUP BY 1")),
            "por_modelo": filas("", (
                f"SELECT modelo AS valor, COUNT(*) AS n "
                f"FROM v_motor{where_ent} GROUP BY 1 ORDER BY n DESC, valor")),
            "por_conppa": filas("", (
                f"SELECT COALESCE(conppa_nombre, 'SIN CONPPA') AS valor, COUNT(*) AS n "
                f"FROM v_motor{where_ent} GROUP BY 1 ORDER BY n DESC, valor")),
            # requisito 7: barras agrupadas por Estado geográfico separando H/M
            "por_geo_hm": [
                dict(f) for f in conn.execute(
                    "SELECT COALESCE(estado_geo, '(sin dato)') AS valor, "
                    "SUM(CASE WHEN beneficiario_sexo = 'M' THEN 1 ELSE 0 END) AS hombres, "
                    "SUM(CASE WHEN beneficiario_sexo = 'F' THEN 1 ELSE 0 END) AS mujeres, "
                    "COUNT(*) AS n "
                    f"FROM v_motor{where_ent} GROUP BY 1 ORDER BY n DESC, valor",
                    params,
                )
            ],
            "contexto_estado": _grupo(conn, where, params, "estado"),
            "contexto_ubicacion": _grupo(conn, where, params, "ubicacion_fisica"),
            "contexto_sexo": filas("", (
                f"SELECT CASE beneficiario_sexo WHEN 'M' THEN 'Hombres' "
                f"WHEN 'F' THEN 'Mujeres' ELSE 'Sin dato' END AS valor, COUNT(*) AS n "
                f"FROM v_motor{where} GROUP BY 1 ORDER BY n DESC, valor")),
        }
        # orden por mes ascendente (los gráficos leen en orden)
        datos["por_mes"].sort(key=lambda f: f["valor"] or "")
        return _base(datos, "Entregas — estadísticas", f, usuario)
    finally:
        conn.close()


# --------------------------------------------------------------------- R3

def consolidado(filtros: dict[str, Any], usuario: str) -> dict[str, Any]:
    """Reporte consolidado (v3): resumen, modelos, beneficiarios, estados y CONPPA.

    El rango genérico aplica a fecha_entrada; compra y salida tienen rangos
    explícitos (docs/06 §9). Las cifras salen de `condiciones()`, mismas que el
    listado.
    """
    f = _limpiar(filtros)
    conn = db.conectar()
    try:
        where, params = motores_repo.condiciones(f)
        where_ent = (f"{where} AND estado = 'ENTREGADO'" if where
                     else " WHERE estado = 'ENTREGADO'")

        def filas(sql: str) -> list[dict]:
            return [dict(fila) for fila in conn.execute(sql, params)]

        datos = {
            "registros": conn.execute(
                f"SELECT COUNT(*) AS n FROM v_motor{where}", params
            ).fetchone()["n"],
            "resumen": dict(conn.execute(
                "SELECT COALESCE(SUM(estado = 'DISPONIBLE'), 0) AS disponibles, "
                "COALESCE(SUM(estado = 'ASIGNADO'), 0) AS asignados, "
                f"COALESCE(SUM(estado = 'ENTREGADO'), 0) AS entregados "
                f"FROM v_motor{where}", params).fetchone()),
            "modelos": filas(
                "SELECT modelo, COUNT(*) AS total, "
                "COALESCE(SUM(estado = 'DISPONIBLE'), 0) AS disponible "
                f"FROM v_motor{where} GROUP BY modelo ORDER BY modelo"),
            "por_beneficiario": filas(
                "SELECT COALESCE(beneficiario_nombre, '(sin beneficiario)') AS valor, "
                "beneficiario_cedula AS cedula, "
                "COALESCE(conppa_nombre, '(sin CONPPA)') AS conppa, "
                "COALESCE(estado_geo, '(sin dato)') AS estado_geo, "
                "COUNT(*) AS n "
                f"FROM v_motor{where_ent} GROUP BY beneficiario_id "
                "ORDER BY n DESC, valor"),
            # requisito 7: barras agrupadas por Estado geográfico separando H/M
            "por_geo_hm": filas(
                "SELECT COALESCE(estado_geo, '(sin dato)') AS valor, "
                "SUM(CASE WHEN beneficiario_sexo = 'M' THEN 1 ELSE 0 END) AS hombres, "
                "SUM(CASE WHEN beneficiario_sexo = 'F' THEN 1 ELSE 0 END) AS mujeres, "
                "COUNT(*) AS n "
                f"FROM v_motor{where_ent} GROUP BY 1 ORDER BY n DESC, valor"),
            # conppa y su ubicación de catálogo (subconsulta → where sin ambigüedad)
            "por_conppa": [dict(fila) for fila in conn.execute(
                "SELECT COALESCE(t.conppa_nombre, 'SIN CONPPA') AS valor, "
                "COALESCE(ge.nombre, '(sin dato)') AS estado_geo, "
                "COALESCE(gm.nombre, '(sin dato)') AS municipio, t.n "
                "FROM (SELECT conppa_id, conppa_nombre, COUNT(*) AS n "
                f"FROM v_motor{where_ent} "
                "GROUP BY conppa_id, conppa_nombre) t "
                "LEFT JOIN conppa c ON c.id = t.conppa_id "
                "LEFT JOIN geo_municipio gm ON gm.id = c.municipio_id "
                "LEFT JOIN geo_estado ge ON ge.id = gm.estado_id "
                "ORDER BY t.n DESC, valor", params)],
        }
        return _base(datos, "Reporte consolidado", f, usuario)
    finally:
        conn.close()


# ------------------------------------------------------------------- acta

def datos_acta(numero: str, usuario: str) -> dict[str, Any]:
    conn = db.conectar()
    try:
        where, params = motores_repo.condiciones({"numero_acta": numero})
        motores = [
            dict(f) for f in conn.execute(
                f"SELECT * FROM v_motor{where} ORDER BY serial", params
            )
        ]
        if not motores:
            raise no_encontrado(f"Acta {numero}")
        acta = conn.execute(
            "SELECT * FROM acta_entrega WHERE numero_acta = ?", (numero,)
        ).fetchone()
        return _base({
            "numero": numero,
            "acta": dict(acta) if acta else {},
            "motores": motores,
            "registros": len(motores),
        }, f"Acta de entrega {numero}", {}, usuario)
    finally:
        conn.close()


# -------------------------------------------------------------------- CSV

def csv_inventario(datos: dict[str, Any]) -> str:
    buf = io.StringIO()
    escritor = csv.writer(buf, lineterminator="\r\n")
    escritor.writerow([
        "serial", "modelo", "cantidad", "fecha_compra", "fecha_entrada",
        "fecha_salida", "estado", "ubicacion", "beneficiario", "cedula_rif",
        "sexo", "conppa", "municipio", "estado_geo", "numero_acta", "notas",
    ])
    for m in datos["items"]:
        escritor.writerow([
            m["serial"], m["modelo"], m["cantidad"], m["fecha_compra"] or "",
            m["fecha_entrada"] or "", m["fecha_salida"] or "", m["estado"],
            m["ubicacion_fisica"], m["beneficiario_nombre"] or "",
            m["beneficiario_cedula"] or "", m["beneficiario_sexo"] or "",
            m["conppa_nombre"] or "", m["municipio"] or "", m["estado_geo"] or "",
            m["numero_acta"] or "", m["notas"] or "",
        ])
    return buf.getvalue()


def csv_entregas(datos: dict[str, Any]) -> str:
    buf = io.StringIO()
    escritor = csv.writer(buf, lineterminator="\r\n")
    escritor.writerow([
        "serial", "modelo", "beneficiario", "cedula_rif", "sexo",
        "conppa", "numero_acta", "fecha_salida", "estado_geo", "municipio",
    ])
    for m in datos["detalle"]:
        escritor.writerow([
            m["serial"], m["modelo"], m["beneficiario_nombre"] or "",
            m["beneficiario_cedula"] or "", m["beneficiario_sexo"] or "",
            m["conppa_nombre"] or "", m["numero_acta"] or "",
            m["fecha_salida"] or "", m["estado_geo"] or "", m["municipio"] or "",
        ])
    return buf.getvalue()
