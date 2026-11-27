"""Rutas CRUD y transiciones de motores (T1–T8). Lectura: ambos roles; mutación: ADMIN."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query

from ..modelos import (
    AnularEntregaEntrada,
    AsignarEntrada,
    EntregarEntrada,
    LiberarEntrada,
    MotorActualizar,
    MotorEntrada,
    MotorLoteEntrada,
    TrasladarEntrada,
)
from ..servicios import motor_servicio
from .deps import requiere_admin, usuario_actual

router = APIRouter(prefix="/motores", tags=["motores"])


@router.get("")
def listar_motores(
    q: Optional[str] = None,
    serial: Optional[str] = None,
    estado: Optional[str] = None,
    ubicacion: Optional[str] = None,
    modelo: Optional[str] = None,
    conppa_id: Optional[int] = None,
    beneficiario_id: Optional[int] = None,
    estado_geo: Optional[str] = None,
    municipio: Optional[str] = None,
    numero_acta: Optional[str] = None,
    beneficiario_nombre: Optional[str] = None,
    beneficiario_cedula: Optional[str] = None,
    beneficiario_texto: Optional[str] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    fecha_compra_desde: Optional[str] = None,
    fecha_compra_hasta: Optional[str] = None,
    fecha_salida_desde: Optional[str] = None,
    fecha_salida_hasta: Optional[str] = None,
    orden: str = "serial",
    direccion: str = "ASC",
    pagina: int = Query(1, ge=1),
    por_pagina: int = Query(25, ge=1, le=200),
    _: dict = Depends(usuario_actual),
) -> dict[str, Any]:
    filtros = {
        "q": q, "serial": serial, "estado": estado, "ubicacion": ubicacion,
        "modelo": modelo,
        "conppa_id": conppa_id, "beneficiario_id": beneficiario_id,
        "estado_geo": estado_geo, "municipio": municipio, "numero_acta": numero_acta,
        "beneficiario_nombre": beneficiario_nombre,
        "beneficiario_cedula": beneficiario_cedula,
        "beneficiario_texto": beneficiario_texto,
        "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        "fecha_compra_desde": fecha_compra_desde,
        "fecha_compra_hasta": fecha_compra_hasta,
        "fecha_salida_desde": fecha_salida_desde,
        "fecha_salida_hasta": fecha_salida_hasta,
    }
    return motor_servicio.listar(
        filtros, orden=orden, direccion=direccion, pagina=pagina, por_pagina=por_pagina
    )


@router.post("/lote", status_code=201)
def registrar_lote(datos: MotorLoteEntrada,
                   usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.registrar_lote(datos, actor=usuario["usuario"])


@router.post("", status_code=201)
def registrar_motor(datos: MotorEntrada,
                    usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.registrar(datos, actor=usuario["usuario"])


@router.get("/{serial}")
def obtener_motor(serial: str, _: dict = Depends(usuario_actual)) -> dict[str, Any]:
    return motor_servicio.obtener(serial)


@router.get("/{serial}/historial")
def historial(serial: str, _: dict = Depends(usuario_actual)
              ) -> list[dict[str, Any]]:
    return motor_servicio.historial(serial)


@router.put("/{serial}")
def editar_motor(
    serial: str, datos: MotorActualizar, usuario: dict = Depends(requiere_admin)
) -> dict[str, Any]:
    return motor_servicio.editar(serial, datos, actor=usuario["usuario"])


@router.delete("/{serial}")
def baja_motor(
    serial: str,
    confirmar: bool = Query(False),
    usuario: dict = Depends(requiere_admin),
) -> dict[str, Any]:
    return motor_servicio.baja(serial, confirmar, actor=usuario["usuario"])


@router.post("/{serial}/trasladar")
def trasladar(serial: str, datos: TrasladarEntrada,
              usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.trasladar(serial, datos, actor=usuario["usuario"])


@router.post("/{serial}/asignar")
def asignar(serial: str, datos: AsignarEntrada,
            usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.asignar(serial, datos, actor=usuario["usuario"])


@router.put("/{serial}/asignacion")
def editar_asignacion(serial: str, datos: AsignarEntrada,
                      usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    """Completa/corrige pescador, CONPPA y sede de un motor ya ASIGNADO."""
    return motor_servicio.editar_asignacion(serial, datos, actor=usuario["usuario"])


@router.post("/{serial}/liberar")
def liberar(serial: str, datos: LiberarEntrada,
            usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.liberar(serial, datos, actor=usuario["usuario"])


@router.post("/{serial}/entregar")
def entregar(serial: str, datos: EntregarEntrada,
             usuario: dict = Depends(requiere_admin)) -> dict[str, Any]:
    return motor_servicio.entregar(serial, datos, actor=usuario["usuario"])


@router.post("/{serial}/anular-entrega")
def anular_entrega(
    serial: str, datos: AnularEntregaEntrada, usuario: dict = Depends(requiere_admin)
) -> dict[str, Any]:
    return motor_servicio.anular_entrega(serial, datos, actor=usuario["usuario"])
