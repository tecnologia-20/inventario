"""Agregados del tablero de control (docs/02 §2)."""
from __future__ import annotations

from typing import Any

from .. import db
from ..repos import motores_repo


def resumen() -> dict[str, Any]:
    conn = db.conectar()
    try:
        totales = conn.execute(
            """SELECT COUNT(*) AS motores,
                      COALESCE(SUM(cantidad), 0) AS unidades,
                      COALESCE(SUM(estado = 'DISPONIBLE'), 0) AS disponibles,
                      COALESCE(SUM(estado = 'ASIGNADO'), 0) AS asignados,
                      COALESCE(SUM(estado = 'ENTREGADO'), 0) AS entregados
               FROM motor"""
        ).fetchone()
        entregas_mes = [
            dict(f) for f in conn.execute(
                """SELECT substr(fecha_salida, 1, 7) AS mes, COUNT(*) AS n
                   FROM motor WHERE estado = 'ENTREGADO' AND fecha_salida IS NOT NULL
                   GROUP BY mes ORDER BY mes"""
            )
        ]
        entregas_sexo = [
            dict(f) for f in conn.execute(
                """SELECT CASE b.sexo WHEN 'M' THEN 'Hombres'
                                     WHEN 'F' THEN 'Mujeres'
                                     ELSE 'Institucional/Sin dato' END AS grupo,
                          COUNT(*) AS n
                   FROM motor m LEFT JOIN beneficiario b ON b.id = m.beneficiario_id
                   WHERE m.estado = 'ENTREGADO'
                   GROUP BY COALESCE(b.sexo, '-') ORDER BY n DESC"""
            )
        ]
        recientes = [
            dict(f) for f in conn.execute(
                """SELECT fecha_hora, tipo, serial, estado_anterior, estado_nuevo, actor
                   FROM evento_trazabilidad ORDER BY id DESC LIMIT 8"""
            )
        ]
        return {
            "totales": dict(totales),
            "por_estado": motores_repo.contar_por_estado(conn),
            "por_ubicacion": motores_repo.contar_por_ubicacion(conn),
            "por_modelo": [dict(f) for f in motores_repo.contar_grupo(conn, "modelo")],
            "entregas_mes": entregas_mes,
            "entregas_sexo": entregas_sexo,
            "recientes": recientes,
        }
    finally:
        conn.close()


def modulos() -> dict[str, Any]:
    """Datos globales de los módulos del sidebar y la sección Modelos (docs/02 §1.1/§2)."""
    conn = db.conectar()
    try:
        modelos = [
            dict(f) for f in conn.execute(
                """SELECT modelo,
                          COALESCE(SUM(estado = 'DISPONIBLE'), 0) AS disponible
                   FROM motor GROUP BY modelo ORDER BY modelo"""
            )
        ]
        estados = [
            dict(f) for f in conn.execute(
                """SELECT estado_geo AS estado, COUNT(*) AS n
                   FROM v_motor WHERE estado_geo IS NOT NULL
                   GROUP BY 1 ORDER BY n DESC, estado"""
            )
        ]
        conppas = [
            dict(f) for f in conn.execute(
                """SELECT c.id, c.nombre, ge.nombre AS estado,
                          gm.nombre AS municipio, COUNT(m.serial) AS total
                   FROM conppa c
                   LEFT JOIN geo_municipio gm ON gm.id = c.municipio_id
                   LEFT JOIN geo_estado ge ON ge.id = gm.estado_id
                   JOIN motor m ON m.conppa_id = c.id
                   GROUP BY c.id ORDER BY total DESC, c.nombre"""
            )
        ]
        return {"modelos": modelos, "estados": estados, "conppas": conppas}
    finally:
        conn.close()
