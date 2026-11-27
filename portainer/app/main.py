"""Aplicación: API JSON `/api/v1`, páginas Jinja2 `/` y estáticos (tema negro/azul)."""
from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .api import (
    rutas_auth,
    rutas_beneficiarios,
    rutas_catalogos,
    rutas_conppas,
    rutas_dashboard,
    rutas_motores,
    rutas_reportes,
    rutas_tablero,
    rutas_usuarios,
)
from .api.deps import usuario_opcional
from .errores import ErrorDominio
from .web.rutas_paginas import router as router_paginas

RUTAS_PUBLICAS = ("/api/", "/estaticos/", "/login", "/cambiar-password",
                  "/health", "/docs", "/openapi.json", "/redoc")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    db.init_db()  # esquema + 25 estados + admin (idempotente)
    yield


app = FastAPI(
    title="Inventario y Trazabilidad — Motores Parsun (FONPESCA)",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def proteger_paginas(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Sesión para el frontend HTML (docs/05 R17): 303 a /login o /cambiar-password.

    Las rutas /api/** no se redirigen aquí: sus dependencias devuelven 401/403 JSON.
    """
    ruta = request.url.path
    if any(ruta == publica or ruta.startswith(publica) for publica in RUTAS_PUBLICAS):
        respuesta = await call_next(request)
        if ruta.startswith("/estaticos/"):
            # Sin versión en la URL: forzar revalidación para no servir JS/CSS viejos
            # tras una actualización (StaticFiles sólo envía ETag/Last-Modified).
            respuesta.headers["Cache-Control"] = "no-cache"
        return respuesta
    usuario = usuario_opcional(request)
    request.state.usuario = usuario
    if usuario is None:
        return RedirectResponse("/login", status_code=303)
    if usuario["debe_cambiar_pwd"] and ruta != "/cambiar-password":
        return RedirectResponse("/cambiar-password", status_code=303)
    return await call_next(request)


@app.get("/health")
async def health() -> dict[str, bool]:
    """Sondeo de disponibilidad (público)."""
    return {"ok": True}


@app.exception_handler(ErrorDominio)
async def _error_dominio(_request: Request, exc: ErrorDominio) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.como_dict())


@app.exception_handler(RequestValidationError)
async def _error_validacion(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    detalle = []
    for error in exc.errors():
        campo = ".".join(str(p) for p in error["loc"] if p != "body")
        detalle.append(f"{campo or 'datos'}: {error['msg']}")
    return JSONResponse(
        status_code=422,
        content={"codigo": "VALIDACION", "mensaje": "Datos inválidos", "detalle": detalle},
    )


app.mount(
    "/estaticos",
    StaticFiles(directory=Path(__file__).parent / "web" / "estaticos"),
    name="estaticos",
)

_PREFIJO = "/api/v1"
app.include_router(rutas_auth.router, prefix=_PREFIJO)
app.include_router(rutas_motores.router, prefix=_PREFIJO)
app.include_router(rutas_beneficiarios.router, prefix=_PREFIJO)
app.include_router(rutas_conppas.router, prefix=_PREFIJO)
app.include_router(rutas_catalogos.router, prefix=_PREFIJO)
app.include_router(rutas_usuarios.router, prefix=_PREFIJO)
app.include_router(rutas_dashboard.router, prefix=_PREFIJO)
app.include_router(rutas_reportes.router, prefix=_PREFIJO)
app.include_router(rutas_tablero.router, prefix=_PREFIJO)
app.include_router(router_paginas)
