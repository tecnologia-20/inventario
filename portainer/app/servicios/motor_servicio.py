"""Máquina de estados del motor: transiciones T1–T8 y reglas R1–R12 (docs/03).

Toda función de mutación abre su propia transacción (commit o rollback atómico)
y escribe `evento_trazabilidad` dentro de la misma (R9).
"""
from __future__ import annotations

import sqlite3
from typing import Any

from .. import db
from ..errores import ErrorDominio, conflict, no_encontrado, validacion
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
from ..repos import (
    actas_repo,
    beneficiarios_repo,
    conppas_repo,
    motores_repo,
    trazabilidad_repo,
)

UBICACION_ENTREGADO = "ENTREGADO"


def _motor(conn: sqlite3.Connection, serial: str) -> sqlite3.Row:
    fila = motores_repo.obtener_registro(conn, serial)
    if fila is None:
        raise no_encontrado(f"Motor {serial}")
    return fila


def _fila(serial: str, conn: sqlite3.Connection) -> dict[str, Any]:
    return dict(motores_repo.obtener(conn, serial) or {})


# ------------------------------------------------------------------ T1 registro

def registrar(datos: MotorEntrada, actor: str) -> dict[str, Any]:
    with db.transaccion() as conn:
        if motores_repo.obtener_registro(conn, datos.serial) is not None:
            raise conflict("SERIAL_DUPLICADO", f"El serial {datos.serial} ya está registrado")
        motores_repo.insertar(conn, datos.model_dump())
        trazabilidad_repo.registrar(
            conn, serial=datos.serial, tipo="REGISTRO",
            estado_anterior=None, estado_nuevo="DISPONIBLE",
            ubicacion_anterior=None, ubicacion_nueva=datos.ubicacion_fisica,
            actor=actor,
        )
        return _fila(datos.serial, conn)


def registrar_lote(datos: MotorLoteEntrada, actor: str) -> dict[str, Any]:
    """R7: todos los seriales se validan antes de insertar cualquiera."""
    with db.transaccion() as conn:
        existentes = [s for s in datos.seriales if motores_repo.obtener_registro(conn, s)]
        if existentes:
            raise ErrorDominio(
                "SERIAL_DUPLICADO",
                "El lote contiene seriales ya registrados; no se insertó ninguno",
                409, existentes,
            )
        for serial in datos.seriales:
            motores_repo.insertar(conn, {
                "serial": serial, "modelo": datos.modelo, "cantidad": 1,
                "fecha_compra": datos.fecha_compra, "fecha_entrada": datos.fecha_entrada,
                "ubicacion_fisica": datos.ubicacion_fisica, "pata": datos.pata,
                "notas": datos.notas,
            })
            trazabilidad_repo.registrar(
                conn, serial=serial, tipo="REGISTRO",
                estado_anterior=None, estado_nuevo="DISPONIBLE",
                ubicacion_anterior=None, ubicacion_nueva=datos.ubicacion_fisica,
                actor=actor,
            )
        return {"registrados": len(datos.seriales), "seriales": datos.seriales}


# ---------------------------------------------------------------- T2 traslado

def trasladar(serial: str, datos: TrasladarEntrada, actor: str) -> dict[str, Any]:
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] == "ENTREGADO":
            raise conflict("MOTOR_ENTREGADO", "Un motor ENTREGADO no admite traslado")
        if m["ubicacion_fisica"] == datos.ubicacion_fisica:
            raise validacion(["la ubicación de destino debe ser distinta a la actual"])
        conn.execute(
            "UPDATE motor SET ubicacion_fisica = ?, actualizado_en = datetime('now','localtime') "
            "WHERE serial = ?",
            (datos.ubicacion_fisica, serial),
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="TRASLADO",
            estado_anterior=m["estado"], estado_nuevo=m["estado"],
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=datos.ubicacion_fisica,
            actor=actor,
        )
        return _fila(serial, conn)


# ----------------------------------------------------------------- T3 asignar

def _beneficiario_escrito(conn: sqlite3.Connection, datos: AsignarEntrada
                          ) -> sqlite3.Row | None:
    """Ubica al beneficiario escrito en el formulario: cédula exacta → nombre
    exacto (insensible a mayúsculas). `None` si no existe todavía."""
    if datos.beneficiario_cedula:
        existente = beneficiarios_repo.obtener_por_cedula(conn, datos.beneficiario_cedula)
        if existente is not None:
            return existente
    if datos.beneficiario_nombre:
        for fila in beneficiarios_repo.listar(conn, q=datos.beneficiario_nombre):
            if fila["nombre_razon_social"].lower() == datos.beneficiario_nombre.lower():
                return beneficiarios_repo.obtener(conn, fila["id"])
    return None


def _resolver_sujeto(conn: sqlite3.Connection, datos: AsignarEntrada
                     ) -> tuple[int | None, int | None]:
    """Resuelve el sujeto de una asignación: beneficiario (id existente, o
    nombre/cédula por escritura que se da de alta si aún no existe) y CONPPA
    (id o nombre, creándolo con su sede si hace falta).

    Sólo resuelve y escribe en `beneficiario`/`conppa`; no toca `motor`, para
    que lo compartan `asignar` (DISPONIBLE → ASIGNADO) y `editar_asignacion`
    (corrige datos de un motor ya ASIGNADO)."""
    # sujeto: id existente o nombre/cédula por escritura (buscar o crear)
    beneficiario_id = datos.beneficiario_id
    if beneficiario_id is not None:
        if beneficiarios_repo.obtener(conn, beneficiario_id) is None:
            raise no_encontrado("Beneficiario")
    nuevo_beneficiario = False
    if beneficiario_id is None and datos.beneficiario_nombre:
        existente = _beneficiario_escrito(conn, datos)
        if existente is not None:
            beneficiario_id = existente["id"]
        else:
            if not datos.beneficiario_cedula:
                raise validacion(["la cédula es obligatoria para registrar el beneficiario"])
            if datos.municipio_id is None:
                raise validacion(["el municipio es obligatorio para registrar el beneficiario"])
            # Sexo y edad son opcionales: la tabla `beneficiario` los admite en
            # NULL (schema_sqlite.sql: `sexo TEXT CHECK (sexo IS NULL OR …)`,
            # `edad INTEGER`). Sólo se exigen cédula y municipio.
            nuevo_beneficiario = True

    conppa_id = datos.conppa_id
    conppa_beneficiario = None
    municipio_conppa = None
    if beneficiario_id is not None and not nuevo_beneficiario:
        beneficiario = beneficiarios_repo.obtener(conn, beneficiario_id)
        conppa_beneficiario = beneficiario["conppa_id"]
        municipio_conppa = beneficiario["municipio_id"]
        if conppa_id is None and not datos.conppa_nombre:
            conppa_id = conppa_beneficiario  # R10: CONPPA derivada
    if datos.conppa_nombre:
        # escritura de CONPPA: el nombre existe → se asocia; si no,
        # se crea (sede: municipio del formulario o el del beneficiario)
        conppa_id = conppas_repo.resolver_o_crear_conppa(
            conn, datos.conppa_nombre, datos.municipio_id or municipio_conppa)
    if conppa_beneficiario and conppa_id != conppa_beneficiario:
        raise validacion(["el CONPPA indicado no coincide con el del beneficiario"])
    if conppa_id is not None and conppas_repo.obtener_conppa(conn, conppa_id) is None:
        raise no_encontrado("CONPPA")

    if nuevo_beneficiario:
        try:
            beneficiario_id = beneficiarios_repo.crear(conn, {
                "nombre_razon_social": datos.beneficiario_nombre,
                "cedula_rif": datos.beneficiario_cedula,
                "tipo": "NATURAL",
                "sexo": datos.beneficiario_sexo,
                "edad": datos.beneficiario_edad,
                "conppa_id": conppa_id,
                "municipio_id": datos.municipio_id,
                "telefono": None,
                "direccion": None,
            })
        except sqlite3.IntegrityError as e:
            if "UNIQUE" in str(e):
                raise conflict(
                    "CEDULA_DUPLICADA",
                    f"La cédula/RIF {datos.beneficiario_cedula} ya está registrada",
                ) from None
            raise conflict("RESTRICCION", f"alta de beneficiario: {e}") from None

    return beneficiario_id, conppa_id


def asignar(serial: str, datos: AsignarEntrada, actor: str) -> dict[str, Any]:
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] != "DISPONIBLE":
            raise conflict("YA_ASIGNADO", f"El motor {serial} no está DISPONIBLE para asignar")

        beneficiario_id, conppa_id = _resolver_sujeto(conn, datos)

        conn.execute(
            "UPDATE motor SET estado = 'ASIGNADO', beneficiario_id = ?, conppa_id = ?, "
            "actualizado_en = datetime('now','localtime') WHERE serial = ?",
            (beneficiario_id, conppa_id, serial),
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="ASIGNACION",
            estado_anterior="DISPONIBLE", estado_nuevo="ASIGNADO",
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=m["ubicacion_fisica"],
            beneficiario_id=beneficiario_id, conppa_id=conppa_id, actor=actor,
        )
        return _fila(serial, conn)


def _corregir_beneficiario(conn: sqlite3.Connection, beneficiario_id: int,
                           datos: AsignarEntrada) -> None:
    """Corrige sobre la marcha los datos del pescador ya registrado cuando el
    formulario trae valores distintos. Lo usa sólo `editar_asignacion`:
    `asignar` enlaza o da de alta, no reescribe a nadie.

    No toca `conppa_id` (R10: el CONPPA del pescador se deriva, no se pisa) ni
    `municipio_id` (en el formulario es la sede del CONPPA escrito / el
    municipio de un beneficiario nuevo, no la residencia del que ya existe)."""
    actual = beneficiarios_repo.obtener(conn, beneficiario_id)
    if actual is None:
        return
    campos: dict[str, Any] = {}
    if datos.beneficiario_nombre and datos.beneficiario_nombre != actual["nombre_razon_social"]:
        campos["nombre_razon_social"] = datos.beneficiario_nombre
    if datos.beneficiario_cedula and datos.beneficiario_cedula != actual["cedula_rif"]:
        choque = beneficiarios_repo.obtener_por_cedula(conn, datos.beneficiario_cedula)
        if choque is not None and choque["id"] != beneficiario_id:
            raise conflict(
                "CEDULA_DUPLICADA",
                f"La cédula {datos.beneficiario_cedula} ya pertenece a "
                f"{choque['nombre_razon_social']}",
            )
        campos["cedula_rif"] = datos.beneficiario_cedula
    if datos.beneficiario_sexo and datos.beneficiario_sexo != actual["sexo"]:
        campos["sexo"] = datos.beneficiario_sexo
    if datos.beneficiario_edad is not None and datos.beneficiario_edad != actual["edad"]:
        campos["edad"] = datos.beneficiario_edad
    if campos:
        beneficiarios_repo.actualizar(conn, beneficiario_id, campos)


def editar_asignacion(serial: str, datos: AsignarEntrada, actor: str) -> dict[str, Any]:
    """Completa o corrige los datos del pescador, el CONPPA y la sede de un
    motor ya ASIGNADO, sin mover su estado.

    Los DISPONIBLES siguen usando `asignar` y los ENTREGADOS quedan fuera (su
    entrega ya está cerrada por acta). Sólo se escriben los campos que trae el
    formulario: el resto de la asignación se conserva."""
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] != "ASIGNADO":
            raise conflict(
                "NO_ASIGNADO",
                f"El motor {serial} no está ASIGNADO; no hay asignación que editar",
            )

        beneficiario_id, conppa_id = _resolver_sujeto(conn, datos)

        # el formulario puede traer correcciones del pescador ya registrado
        # (nombre, cédula, sexo o edad): se aplican antes de tocar el motor
        if beneficiario_id is not None:
            _corregir_beneficiario(conn, beneficiario_id, datos)

        # si el formulario no cambia de pescador, el CONPPA debe respetar el
        # que ese pescador ya tiene (misma regla que al asignar)
        if beneficiario_id is None and m["beneficiario_id"] is not None:
            actual = beneficiarios_repo.obtener(conn, m["beneficiario_id"])
            if (actual is not None and actual["conppa_id"] and conppa_id is not None
                    and conppa_id != actual["conppa_id"]):
                raise validacion(["el CONPPA indicado no coincide con el del beneficiario"])

        campos, valores = [], []
        if beneficiario_id is not None:
            campos.append("beneficiario_id = ?")
            valores.append(beneficiario_id)
        # Los CONPPA placeholder del import ("SIN DATO - …") no son un dato
        # válido: se ignoran si vienen escritos y se retiran si el formulario
        # no trae CONPPA, en lugar de conservarlos en la ficha.
        if conppa_id is not None:
            resuelto = conppas_repo.obtener_conppa(conn, conppa_id)
            if resuelto is not None and resuelto["nombre"].startswith("SIN DATO"):
                conppa_id = None
        if conppa_id is not None:
            campos.append("conppa_id = ?")
            valores.append(conppa_id)
        elif m["conppa_id"] is not None:
            actual = conppas_repo.obtener_conppa(conn, m["conppa_id"])
            if actual is not None and actual["nombre"].startswith("SIN DATO"):
                campos.append("conppa_id = ?")
                valores.append(None)
        if not campos:
            raise validacion(["indique el beneficiario y/o el CONPPA a registrar"])
        valores.append(serial)
        conn.execute(
            f"UPDATE motor SET {', '.join(campos)}, "
            "actualizado_en = datetime('now','localtime') WHERE serial = ?",
            valores,
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="EDICION",
            estado_anterior="ASIGNADO", estado_nuevo="ASIGNADO",
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=m["ubicacion_fisica"],
            beneficiario_id=beneficiario_id or m["beneficiario_id"],
            conppa_id=conppa_id or m["conppa_id"],
            motivo="asignación actualizada: datos del pescador/CONPPA", actor=actor,
        )
        return _fila(serial, conn)


# ------------------------------------------------------------------ T4 liberar

def liberar(serial: str, datos: LiberarEntrada, actor: str) -> dict[str, Any]:
    motivo = datos.motivo.strip()
    if len(motivo) < 3:
        raise validacion(["el motivo de liberación es obligatorio (mínimo 3 caracteres)"])
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] != "ASIGNADO":
            raise conflict("TRANSICION_INVALIDA", "Sólo se libera un motor ASIGNADO")
        conn.execute(
            "UPDATE motor SET estado = 'DISPONIBLE', beneficiario_id = NULL, conppa_id = NULL, "
            "actualizado_en = datetime('now','localtime') WHERE serial = ?",
            (serial,),
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="LIBERACION",
            estado_anterior="ASIGNADO", estado_nuevo="DISPONIBLE",
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=m["ubicacion_fisica"],
            motivo=motivo, actor=actor,
        )
        return _fila(serial, conn)


# ------------------------------------------------------------------ T5 entregar

def entregar(serial: str, datos: EntregarEntrada, actor: str) -> dict[str, Any]:
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] == "ENTREGADO":
            raise conflict("MOTOR_ENTREGADO", f"El motor {serial} ya fue entregado")
        if m["estado"] != "ASIGNADO":
            raise conflict("SIN_ASIGNACION", "Sin asignación previa; asigne el motor antes de entregarlo")
        if datos.fecha_salida < m["fecha_entrada"]:
            raise validacion(["fecha_salida no puede ser anterior a fecha_entrada"])

        acta = actas_repo.obtener_por_numero(conn, datos.numero_acta)
        if acta:
            # R4: el bloque de un acta comparte beneficiario/CONPPA
            for existente in actas_repo.motores_del_acta(conn, acta["id"]):
                if (existente["beneficiario_id"] != m["beneficiario_id"]
                        or existente["conppa_id"] != m["conppa_id"]):
                    raise conflict(
                        "ACTA_DUPLICADA",
                        f"El acta {datos.numero_acta} ya se usó con otro beneficiario/CONPPA",
                    )
            acta_id = int(acta["id"])
        else:
            acta_id = actas_repo.crear(conn, {
                "numero_acta": datos.numero_acta,
                "fecha_acta": datos.fecha_acta or datos.fecha_salida,
                "lugar": datos.lugar, "recibido_por": datos.recibido_por,
                "observaciones": datos.observaciones,
            })

        conn.execute(
            "UPDATE motor SET estado = 'ENTREGADO', ubicacion_fisica = 'ENTREGADO', "
            "fecha_salida = ?, acta_id = ?, actualizado_en = datetime('now','localtime') "
            "WHERE serial = ?",
            (datos.fecha_salida, acta_id, serial),
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="ENTREGA",
            estado_anterior="ASIGNADO", estado_nuevo="ENTREGADO",
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=UBICACION_ENTREGADO,
            beneficiario_id=m["beneficiario_id"], conppa_id=m["conppa_id"],
            acta_id=acta_id, actor=actor,
        )
        return _fila(serial, conn)


# ------------------------------------------------------- T6 anular entrega (R5)

def anular_entrega(serial: str, datos: AnularEntregaEntrada, actor: str) -> dict[str, Any]:
    motivo = datos.motivo.strip()
    if len(motivo) < 3:
        raise validacion(["el motivo de anulación es obligatorio (mínimo 3 caracteres)"])
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] != "ENTREGADO":
            raise conflict("TRANSICION_INVALIDA", "Sólo se anula la entrega de un motor ENTREGADO")
        # R5: un solo paso hacia atrás; se restaura la ubicación previa a la entrega
        evento = trazabilidad_repo.ultimo(conn, serial)
        ubicacion_previa = (
            evento["ubicacion_anterior"]
            if evento is not None and evento["tipo"] == "ENTREGA" and evento["ubicacion_anterior"]
            else "RESGUARDO"
        )
        conn.execute(
            "UPDATE motor SET estado = 'ASIGNADO', ubicacion_fisica = ?, fecha_salida = NULL, "
            "acta_id = NULL, actualizado_en = datetime('now','localtime') WHERE serial = ?",
            (ubicacion_previa, serial),
        )
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="ANULACION_ENTREGA",
            estado_anterior="ENTREGADO", estado_nuevo="ASIGNADO",
            ubicacion_anterior=UBICACION_ENTREGADO, ubicacion_nueva=ubicacion_previa,
            beneficiario_id=m["beneficiario_id"], conppa_id=m["conppa_id"],
            motivo=motivo, actor=actor,
        )
        return _fila(serial, conn)


# ------------------------------------------------------------------ T7 edición

def editar(serial: str, datos: MotorActualizar, actor: str) -> dict[str, Any]:
    campos = datos.model_dump(exclude_unset=True)
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] == "ENTREGADO":
            raise conflict("MOTOR_ENTREGADO", "Ficha bloqueada: anule la entrega para editarla")
        fecha_compra = campos.get("fecha_compra") or m["fecha_compra"]
        fecha_entrada = campos.get("fecha_entrada") or m["fecha_entrada"]
        if fecha_compra > fecha_entrada:
            raise validacion(["fecha_compra no puede ser posterior a fecha_entrada"])
        motores_repo.actualizar(conn, serial, campos)
        trazabilidad_repo.registrar(
            conn, serial=serial, tipo="EDICION",
            estado_anterior=m["estado"], estado_nuevo=m["estado"],
            ubicacion_anterior=m["ubicacion_fisica"], ubicacion_nueva=m["ubicacion_fisica"],
            motivo=", ".join(sorted(campos)) or "sin cambios", actor=actor,
        )
        return _fila(serial, conn)


# --------------------------------------------------------------------- T8 baja

def baja(serial: str, confirmar: bool, actor: str) -> dict[str, Any]:
    with db.transaccion() as conn:
        m = _motor(conn, serial)
        if m["estado"] != "DISPONIBLE":
            raise conflict("TRANSICION_INVALIDA", "Sólo se da de baja un motor DISPONIBLE")
        if not confirmar:
            raise validacion(["la baja requiere confirmación explícita (?confirmar=true)"])
        motores_repo.eliminar(conn, serial)
        return {"serial": serial, "baja": True, "actor": actor}


# ------------------------------------------------------------------ consultas

def obtener(serial: str) -> dict[str, Any]:
    conn = db.conectar()
    try:
        fila = motores_repo.obtener(conn, serial)
        if fila is None:
            raise no_encontrado(f"Motor {serial}")
        return dict(fila)
    finally:
        conn.close()


def historial(serial: str) -> list[dict[str, Any]]:
    conn = db.conectar()
    try:
        if motores_repo.obtener_registro(conn, serial) is None:
            raise no_encontrado(f"Motor {serial}")
        return [dict(f) for f in trazabilidad_repo.historial(conn, serial)]
    finally:
        conn.close()


def listar(
    filtros: dict[str, Any], orden: str = "serial", direccion: str = "ASC",
    pagina: int = 1, por_pagina: int = 25,
) -> dict[str, Any]:
    conn = db.conectar()
    try:
        filas, total = motores_repo.listar(
            conn, filtros, orden=orden, direccion=direccion,
            pagina=pagina, por_pagina=por_pagina,
        )
        return {
            "items": [dict(f) for f in filas],
            "total": total,
            "pagina": pagina,
            "por_pagina": por_pagina,
            "paginas": max((total + por_pagina - 1) // por_pagina, 1),
        }
    finally:
        conn.close()
