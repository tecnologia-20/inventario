"""Alta, consulta y baja de beneficiarios, CONPPA y municipios (catálogos)."""
from __future__ import annotations

import sqlite3
from typing import Any

from .. import db
from ..errores import ErrorDominio, conflict, no_encontrado
from ..modelos import BeneficiarioEntrada, ConppaEntrada, MunicipioEntrada
from ..repos import beneficiarios_repo, conppas_repo


def _integridad(e: sqlite3.IntegrityError, contexto: str) -> ErrorDominio:
    texto = str(e)
    if "UNIQUE" in texto:
        return conflict("DATO_DUPLICADO", f"{contexto}: el valor ya existe")
    if "FOREIGN KEY" in texto:
        return conflict("REFERENCIA_INVALIDA", f"{contexto}: municipio o CONPPA inexistente")
    return conflict("RESTRICCION", f"{contexto}: {texto}")


# ----------------------------------------------------------- beneficiarios

def crear_beneficiario(datos: BeneficiarioEntrada) -> dict[str, Any]:
    with db.transaccion() as conn:
        if beneficiarios_repo.obtener_por_cedula(conn, datos.cedula_rif) is not None:
            raise conflict(
                "CEDULA_DUPLICADA", f"La cédula/RIF {datos.cedula_rif} ya está registrada"
            )
        conppa_id = datos.conppa_id
        if conppa_id is None and datos.conppa_nombre:
            # escritura de CONPPA: si el nombre no existe en catálogo se crea
            # con el municipio del alta (los formularios escriben, no seleccionan)
            conppa_id = conppas_repo.resolver_o_crear_conppa(
                conn, datos.conppa_nombre, datos.municipio_id)
        try:
            beneficiario_id = beneficiarios_repo.crear(conn, {
                "nombre_razon_social": datos.nombre_razon_social,
                "cedula_rif": datos.cedula_rif,
                "tipo": datos.tipo,
                "sexo": datos.sexo,
                "edad": datos.edad,
                "conppa_id": conppa_id,
                "municipio_id": datos.municipio_id,
                "telefono": datos.telefono,
                "direccion": datos.direccion,
            })
        except sqlite3.IntegrityError as e:
            raise _integridad(e, "alta de beneficiario") from None
        return dict(beneficiarios_repo.obtener(conn, beneficiario_id))


def listar_beneficiarios(q: str | None = None, conppa_id: int | None = None,
                         estado_id: int | None = None) -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        return [dict(f) for f in beneficiarios_repo.listar(
            conn, q=q, conppa_id=conppa_id, estado_id=estado_id)]
    finally:
        conn.close()


def obtener_beneficiario(beneficiario_id: int) -> dict[str, Any]:
    conn = db.conectar()
    try:
        fila = beneficiarios_repo.obtener(conn, beneficiario_id)
        if fila is None:
            raise no_encontrado("Beneficiario")
        return dict(fila)
    finally:
        conn.close()


def eliminar_beneficiario(beneficiario_id: int) -> dict[str, Any]:
    with db.transaccion() as conn:
        if beneficiarios_repo.obtener(conn, beneficiario_id) is None:
            raise no_encontrado("Beneficiario")
        # R12: con motores no se elimina
        if beneficiarios_repo.motores_asociados(conn, beneficiario_id) > 0:
            raise conflict("EN_USO", "El beneficiario tiene motores asociados y no puede eliminarse")
        try:
            beneficiarios_repo.eliminar(conn, beneficiario_id)
        except sqlite3.IntegrityError as e:
            raise conflict("EN_USO", "El beneficiario tiene motores asociados y no puede eliminarse") from None
        return {"id": beneficiario_id, "eliminado": True}


# ------------------------------------------------------------------ CONPPA

def crear_conppa(datos: ConppaEntrada) -> dict[str, Any]:
    with db.transaccion() as conn:
        try:
            conppa_id = conppas_repo.crear_conppa(conn, {
                "nombre": datos.nombre,
                "codigo": datos.codigo,
                "municipio_id": datos.municipio_id,
            })
        except sqlite3.IntegrityError as e:
            raise _integridad(e, "alta de CONPPA") from None
        return dict(conppas_repo.obtener_conppa(conn, conppa_id))


def listar_conppas(q: str | None = None) -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        return [dict(f) for f in conppas_repo.listar_conppas(conn, q=q)]
    finally:
        conn.close()


def obtener_conppa(conppa_id: int) -> dict[str, Any]:
    conn = db.conectar()
    try:
        fila = conppas_repo.obtener_conppa(conn, conppa_id)
        if fila is None:
            raise no_encontrado("CONPPA")
        return dict(fila)
    finally:
        conn.close()


def eliminar_conppa(conppa_id: int) -> dict[str, Any]:
    with db.transaccion() as conn:
        if conppas_repo.obtener_conppa(conn, conppa_id) is None:
            raise no_encontrado("CONPPA")
        if conppas_repo.motores_asociados_conppa(conn, conppa_id) > 0:
            raise conflict("EN_USO", "El CONPPA tiene motores asociados y no puede eliminarse")
        try:
            conppas_repo.eliminar_conppa(conn, conppa_id)
        except sqlite3.IntegrityError:
            raise conflict("EN_USO", "El CONPPA está en uso y no puede eliminarse") from None
        return {"id": conppa_id, "eliminado": True}


# ------------------------------------------------------------- catálogos

def listar_estados() -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        return [dict(f) for f in conppas_repo.estados(conn)]
    finally:
        conn.close()


def listar_municipios(estado_id: int | None = None) -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        return [dict(f) for f in conppas_repo.municipios(conn, estado_id=estado_id)]
    finally:
        conn.close()


def crear_municipio(datos: MunicipioEntrada) -> dict[str, Any]:
    with db.transaccion() as conn:
        try:
            municipio_id = conppas_repo.crear_municipio(
                conn, datos.estado_id, datos.nombre
            )
        except sqlite3.IntegrityError as e:
            raise _integridad(e, "alta de municipio") from None
        for fila in conppas_repo.municipios(conn):
            if fila["id"] == municipio_id:
                return dict(fila)
        raise no_encontrado("Municipio")
