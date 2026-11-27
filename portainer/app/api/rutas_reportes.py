"""Endpoints de reportes R1/R2: PDF carta, CSV y datos del acta (docs/06)."""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, Response

from ..servicios import reporte_pdf_servicio, reportes_servicio
from .deps import usuario_actual

router = APIRouter(prefix="/reportes", tags=["reportes"])


def _filtros(
    fecha_desde: Optional[str], fecha_hasta: Optional[str], estado: Optional[str],
    ubicacion: Optional[str], modelo: Optional[str], conppa_id: Optional[int],
    beneficiario_id: Optional[int], estado_geo: Optional[str], municipio: Optional[str],
    numero_acta: Optional[str], q: Optional[str],
    beneficiario_nombre: Optional[str], beneficiario_cedula: Optional[str],
    beneficiario_texto: Optional[str],
    fecha_compra_desde: Optional[str], fecha_compra_hasta: Optional[str],
    fecha_salida_desde: Optional[str], fecha_salida_hasta: Optional[str],
) -> dict:
    valores = {
        "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta, "estado": estado,
        "ubicacion": ubicacion, "modelo": modelo, "conppa_id": conppa_id,
        "beneficiario_id": beneficiario_id, "estado_geo": estado_geo,
        "municipio": municipio, "numero_acta": numero_acta, "q": q,
        "beneficiario_nombre": beneficiario_nombre,
        "beneficiario_cedula": beneficiario_cedula,
        "beneficiario_texto": beneficiario_texto,
        "fecha_compra_desde": fecha_compra_desde,
        "fecha_compra_hasta": fecha_compra_hasta,
        "fecha_salida_desde": fecha_salida_desde,
        "fecha_salida_hasta": fecha_salida_hasta,
    }
    return {k: v for k, v in valores.items() if v not in (None, "")}


def _parametros(
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    estado: Optional[str] = None,
    ubicacion: Optional[str] = None,
    modelo: Optional[str] = None,
    conppa_id: Optional[int] = None,
    beneficiario_id: Optional[int] = None,
    estado_geo: Optional[str] = None,
    municipio: Optional[str] = None,
    numero_acta: Optional[str] = None,
    q: Optional[str] = None,
    beneficiario_nombre: Optional[str] = None,
    beneficiario_cedula: Optional[str] = None,
    beneficiario_texto: Optional[str] = None,
    fecha_compra_desde: Optional[str] = None,
    fecha_compra_hasta: Optional[str] = None,
    fecha_salida_desde: Optional[str] = None,
    fecha_salida_hasta: Optional[str] = None,
) -> dict:
    return _filtros(
        fecha_desde, fecha_hasta, estado, ubicacion, modelo, conppa_id,
        beneficiario_id, estado_geo, municipio, numero_acta, q,
        beneficiario_nombre, beneficiario_cedula, beneficiario_texto,
        fecha_compra_desde, fecha_compra_hasta, fecha_salida_desde, fecha_salida_hasta,
    )


def _descarga(contenido: bytes | str, media: str, nombre: str) -> Response:
    cuerpo = contenido if isinstance(contenido, bytes) else contenido.encode("utf-8")
    return Response(
        content=cuerpo,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/inventario.pdf")
def inventario_pdf(filtros: dict = Depends(_parametros),
                   usuario: dict = Depends(usuario_actual)) -> Response:
    datos = reportes_servicio.inventario(filtros, usuario["usuario"])
    return _descarga(
        reporte_pdf_servicio.build_inventario_pdf(datos),
        "application/pdf", f"inventario_{date.today().isoformat()}.pdf",
    )


@router.get("/inventario.csv")
def inventario_csv(filtros: dict = Depends(_parametros),
                   usuario: dict = Depends(usuario_actual)) -> Response:
    datos = reportes_servicio.inventario(filtros, usuario["usuario"])
    return _descarga(
        "\ufeff" + reportes_servicio.csv_inventario(datos),
        "text/csv; charset=utf-8", f"inventario_{date.today().isoformat()}.csv",
    )


@router.get("/entregas.pdf")
def entregas_pdf(filtros: dict = Depends(_parametros),
                 usuario: dict = Depends(usuario_actual)) -> Response:
    datos = reportes_servicio.entregas(filtros, usuario["usuario"])
    return _descarga(
        reporte_pdf_servicio.build_entregas_pdf(datos),
        "application/pdf", f"entregas_{date.today().isoformat()}.pdf",
    )


@router.get("/entregas.csv")
def entregas_csv(filtros: dict = Depends(_parametros),
                 usuario: dict = Depends(usuario_actual)) -> Response:
    datos = reportes_servicio.entregas(filtros, usuario["usuario"])
    return _descarga(
        "\ufeff" + reportes_servicio.csv_entregas(datos),
        "text/csv; charset=utf-8", f"entregas_{date.today().isoformat()}.csv",
    )


@router.get("/consolidado.pdf")
def consolidado_pdf(filtros: dict = Depends(_parametros),
                    usuario: dict = Depends(usuario_actual)) -> Response:
    """Reporte consolidado (v3): se emite con los filtros del sidebar (docs/06 §9)."""
    datos = reportes_servicio.consolidado(filtros, usuario["usuario"])
    return _descarga(
        reporte_pdf_servicio.build_consolidado_pdf(datos),
        "application/pdf", f"consolidado_{date.today().isoformat()}.pdf",
    )


@router.get("/acta/{numero}")
def datos_acta(numero: str, usuario: dict = Depends(usuario_actual)
               ) -> dict[str, Any]:
    """JSON del acta (la vista imprimible es /reportes/acta/{numero})."""
    return reportes_servicio.datos_acta(numero, usuario["usuario"])
