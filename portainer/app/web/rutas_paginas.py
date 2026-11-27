"""Páginas HTML: shells Jinja2 + JS vanilla que consumen /api/v1.

La protección de sesión vive en el middleware de `app.main` (redirect 303 a
/login y a /cambiar-password); aquí sólo se compone la vista y el contexto.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pathlib import Path

from ..api.deps import usuario_opcional

plantillas = Jinja2Templates(directory=Path(__file__).parent / "plantillas")
router = APIRouter(include_in_schema=False)


def _contexto(request: Request, **extra: Any) -> dict[str, Any]:
    usuario = getattr(request.state, "usuario", None) or usuario_opcional(request)
    return {
        "usuario": usuario,
        "es_admin": bool(usuario and usuario["rol"] == "ADMIN"),
        "ruta": request.url.path,
        **extra,
    }


def _pagina(request: Request, nombre: str, **extra: Any) -> Response:
    return plantillas.TemplateResponse(
        request=request, name=nombre, context=_contexto(request, **extra)
    )


def _pagina_admin(request: Request, nombre: str, **extra: Any) -> Response:
    contexto = _contexto(request, **extra)
    if not contexto["es_admin"]:
        return plantillas.TemplateResponse(
            request=request, name="error.html",
            context={**contexto, "codigo": 403,
                     "mensaje": "RUTA_RESTRINGIDA — esta sección es exclusiva de ADMINISTRADOR"},
            status_code=403,
        )
    return plantillas.TemplateResponse(request=request, name=nombre, context=contexto)


# --------------------------------------------------------------- acceso

@router.get("/login", response_class=HTMLResponse)
def pagina_login(request: Request) -> Response:
    if usuario_opcional(request):
        return RedirectResponse("/", status_code=303)
    return _pagina(request, "login.html")


@router.get("/cambiar-password", response_class=HTMLResponse)
def pagina_cambiar_password(request: Request) -> Response:
    if usuario_opcional(request) is None:
        return RedirectResponse("/login", status_code=303)
    return _pagina(request, "cambiar_password.html")


# --------------------------------------------------------------- operación

@router.get("/", response_class=HTMLResponse)
def pagina_tablero(request: Request) -> Response:
    return _pagina(request, "tablero.html")


@router.get("/motores", response_class=HTMLResponse)
def pagina_motores(request: Request) -> Response:
    return _pagina(request, "motores.html")


@router.get("/motores/nuevo", response_class=HTMLResponse)
def pagina_ingreso(request: Request) -> Response:
    return _pagina_admin(request, "motor_nuevo.html")


@router.get("/motores/{serial}", response_class=HTMLResponse)
def pagina_ficha(request: Request, serial: str) -> Response:
    return _pagina(request, "motor_ficha.html", serial=serial)


@router.get("/asignaciones", response_class=HTMLResponse)
def pagina_asignaciones(request: Request) -> Response:
    return _pagina(request, "asignaciones.html")


@router.get("/asignaciones/vigentes", response_class=HTMLResponse)
def pagina_asignaciones_vigentes(request: Request) -> Response:
    return _pagina(request, "asignaciones_vigentes.html")


@router.get("/beneficiarios", response_class=HTMLResponse)
def pagina_beneficiarios(request: Request) -> Response:
    return _pagina(request, "beneficiarios.html")


@router.get("/beneficiarios/nuevo", response_class=HTMLResponse)
def pagina_beneficiario_nuevo(request: Request) -> Response:
    return _pagina_admin(request, "beneficiario_nuevo.html")


@router.get("/beneficiarios/{beneficiario_id}", response_class=HTMLResponse)
def pagina_beneficiario_detalle(request: Request, beneficiario_id: int) -> Response:
    return _pagina(request, "beneficiario_detalle.html", beneficiario_id=beneficiario_id)


@router.get("/conppas", response_class=HTMLResponse)
def pagina_conppas(request: Request) -> Response:
    return _pagina(request, "conppas.html")


@router.get("/conppas/nuevo", response_class=HTMLResponse)
def pagina_conppa_nuevo(request: Request) -> Response:
    return _pagina_admin(request, "conppa_nuevo.html")


@router.get("/catalogos", response_class=HTMLResponse)
def pagina_catalogos(request: Request) -> Response:
    return _pagina(request, "catalogos.html")


@router.get("/usuarios", response_class=HTMLResponse)
def pagina_usuarios(request: Request) -> Response:
    return _pagina_admin(request, "usuarios.html")


@router.get("/reportes", response_class=HTMLResponse)
def pagina_reportes(request: Request) -> Response:
    return _pagina(request, "reportes.html")


@router.get("/reportes/acta/{numero}", response_class=HTMLResponse)
def pagina_acta(request: Request, numero: str) -> Response:
    """Acta de entrega imprimible (browser → Imprimir / Guardar como PDF)."""
    return _pagina(request, "acta.html", numero=numero)
