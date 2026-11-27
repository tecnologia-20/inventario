"""Esquemas Pydantic: validación de entrada/salida de la API."""
from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Ubicacion = Literal["RESGUARDO", "ALMACEN"]
EstadoMotor = Literal["DISPONIBLE", "ASIGNADO", "ENTREGADO"]
Rol = Literal["ADMIN", "OPERADOR"]
TipoBeneficiario = Literal["NATURAL", "JURIDICO"]
Sexo = Literal["M", "F"]
Pata = Literal["CORTA", "LARGA"]

_SERIAL = re.compile(r"^[A-Z0-9][A-Z0-9._/-]{2,39}$")


def _fecha_iso(v: str) -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise ValueError("formato de fecha requerido YYYY-MM-DD")
    try:
        date.fromisoformat(v)
    except ValueError:
        raise ValueError("fecha inexistente") from None
    return v


def _conppa_nombre(v: str | None) -> str | None:
    """CONPPA escrito en un formulario: vacío → None (sin CONPPA)."""
    if v is None:
        return None
    v = " ".join(v.strip().split())
    if not v:
        return None
    if len(v) < 3:
        raise ValueError("nombre de CONPPA demasiado corto")
    return v


# ---------- Motores ----------

class MotorEntrada(BaseModel):
    serial: str = Field(min_length=3, max_length=40)
    modelo: str = Field(min_length=2, max_length=120)
    cantidad: int = Field(default=1, ge=1, le=999)
    fecha_compra: str
    fecha_entrada: str
    ubicacion_fisica: Ubicacion = "RESGUARDO"
    pata: Pata
    notas: Optional[str] = None

    @field_validator("serial")
    @classmethod
    def _serial(cls, v: str) -> str:
        v = v.strip().upper()
        if not _SERIAL.match(v):
            raise ValueError("serial inválido (3–40 caracteres: letras, números, . _ / -)")
        return v

    @field_validator("fecha_compra", "fecha_entrada")
    @classmethod
    def _fecha(cls, v: str) -> str:
        return _fecha_iso(v)

    @model_validator(mode="after")
    def _orden_fechas(self) -> "MotorEntrada":
        if self.fecha_compra > self.fecha_entrada:
            raise ValueError("fecha_compra no puede ser posterior a fecha_entrada")
        return self


class MotorLoteEntrada(BaseModel):
    modelo: str = Field(min_length=2, max_length=120)
    fecha_compra: str
    fecha_entrada: str
    ubicacion_fisica: Ubicacion = "RESGUARDO"
    pata: Pata
    notas: Optional[str] = None
    seriales: list[str] = Field(default_factory=list)      # 1) seriales explícitos
    prefijo: Optional[str] = None                          # 2) o prefijo + cantidad
    cantidad: Optional[int] = Field(default=None, ge=1, le=500)

    @field_validator("fecha_compra", "fecha_entrada")
    @classmethod
    def _fecha(cls, v: str) -> str:
        return _fecha_iso(v)

    @model_validator(mode="after")
    def _origen_seriales(self) -> "MotorLoteEntrada":
        if self.fecha_compra > self.fecha_entrada:
            raise ValueError("fecha_compra no puede ser posterior a fecha_entrada")
        if self.seriales:
            self.seriales = [s.strip().upper() for s in self.seriales if s.strip()]
            if len(self.seriales) > 500:
                raise ValueError("máximo 500 seriales por lote")
            if len(set(self.seriales)) != len(self.seriales):
                raise ValueError("seriales repetidos dentro del lote")
        elif self.prefijo and self.cantidad:
            base = self.prefijo.strip().upper().rstrip("-")
            ancho = max(4, len(str(self.cantidad)))
            self.seriales = [f"{base}-{i:0{ancho}d}" for i in range(1, self.cantidad + 1)]
        else:
            raise ValueError("indique 'seriales' o 'prefijo' con 'cantidad'")
        for s in self.seriales:
            if not _SERIAL.match(s):
                raise ValueError(f"serial inválido en el lote: {s}")
        return self


class MotorActualizar(BaseModel):
    modelo: Optional[str] = Field(default=None, min_length=2, max_length=120)
    cantidad: Optional[int] = Field(default=None, ge=1, le=999)
    fecha_compra: Optional[str] = None
    fecha_entrada: Optional[str] = None
    pata: Optional[Pata] = None
    notas: Optional[str] = None

    @field_validator("fecha_compra", "fecha_entrada")
    @classmethod
    def _fecha(cls, v: str | None) -> str | None:
        return _fecha_iso(v) if v else v


# ---------- Transiciones de estado ----------

def _cedula_normalizada(v: str) -> str:
    v = v.strip().upper()
    if not re.match(r"^[VJEGPD]-?[0-9]{6,12}(-?[0-9])?$", v):
        raise ValueError("cédula/RIF inválido (ej. V-12345678, J-100000001)")
    return v


class AsignarEntrada(BaseModel):
    beneficiario_id: Optional[int] = None
    # beneficiario por escritura: si la cédula no existe se registra al asignar
    beneficiario_nombre: Optional[str] = Field(default=None, max_length=160)
    beneficiario_cedula: Optional[str] = Field(default=None, max_length=20)
    beneficiario_sexo: Optional[Sexo] = None
    beneficiario_edad: Optional[int] = Field(default=None, ge=1, le=120)
    conppa_id: Optional[int] = None
    conppa_nombre: Optional[str] = Field(default=None, max_length=160)
    municipio_id: Optional[int] = None  # sede del CONPPA escrito / municipio del beneficiario nuevo

    @field_validator("conppa_nombre")
    @classmethod
    def _conppa_escrito(cls, v: str | None) -> str | None:
        return _conppa_nombre(v)

    @field_validator("beneficiario_nombre")
    @classmethod
    def _nombre_escrito(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = " ".join(v.strip().split())
        return v or None

    @field_validator("beneficiario_cedula")
    @classmethod
    def _cedula_escrita(cls, v: str | None) -> str | None:
        return _cedula_normalizada(v) if v else v

    @model_validator(mode="after")
    def _sujeto(self) -> "AsignarEntrada":
        if (self.beneficiario_id is None and not self.beneficiario_nombre
                and self.conppa_id is None and not self.conppa_nombre):
            raise ValueError(
                "requiere beneficiario (id o nombre/cédula), conppa_id o conppa_nombre")
        return self


class LiberarEntrada(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


class TrasladarEntrada(BaseModel):
    ubicacion_fisica: Ubicacion


class EntregarEntrada(BaseModel):
    numero_acta: str = Field(min_length=3, max_length=40)
    fecha_salida: str
    fecha_acta: Optional[str] = None
    lugar: Optional[str] = None
    recibido_por: Optional[str] = None
    observaciones: Optional[str] = None

    @field_validator("numero_acta")
    @classmethod
    def _acta(cls, v: str) -> str:
        v = v.strip().upper()
        if len(v) < 3:
            raise ValueError("número de acta demasiado corto")
        return v

    @field_validator("fecha_salida", "fecha_acta")
    @classmethod
    def _fecha(cls, v: str | None) -> str | None:
        return _fecha_iso(v) if v else v


class AnularEntregaEntrada(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


# ---------- Beneficiarios, CONPPA, catálogo ----------

class BeneficiarioEntrada(BaseModel):
    nombre_razon_social: str = Field(min_length=3, max_length=160)
    cedula_rif: str = Field(min_length=3, max_length=20)
    tipo: TipoBeneficiario = "NATURAL"
    sexo: Optional[Sexo] = None
    edad: Optional[int] = Field(default=None, ge=1, le=120)  # años cumplidos
    conppa_id: Optional[int] = None
    conppa_nombre: Optional[str] = Field(default=None, max_length=160)
    municipio_id: int
    telefono: Optional[str] = None
    direccion: Optional[str] = None

    @field_validator("conppa_nombre")
    @classmethod
    def _conppa_escrito(cls, v: str | None) -> str | None:
        return _conppa_nombre(v)

    @field_validator("nombre_razon_social")
    @classmethod
    def _nombre(cls, v: str) -> str:
        v = " ".join(v.strip().split())
        if len(v) < 3:
            raise ValueError("nombre demasiado corto")
        return v

    @field_validator("cedula_rif")
    @classmethod
    def _cedula(cls, v: str) -> str:
        return _cedula_normalizada(v)

    @model_validator(mode="after")
    def _sexo_natural(self) -> "BeneficiarioEntrada":
        if self.tipo == "NATURAL" and self.sexo is None:
            raise ValueError("persona natural requiere sexo (M/F)")
        if self.tipo == "JURIDICO":
            self.sexo = None
        return self


class ConppaEntrada(BaseModel):
    nombre: str = Field(min_length=3, max_length=160)
    codigo: Optional[str] = Field(default=None, max_length=30)
    municipio_id: Optional[int] = None

    @field_validator("nombre", "codigo")
    @classmethod
    def _texto(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = " ".join(v.strip().split())
        return v.upper() if v == v.upper() else v


class MunicipioEntrada(BaseModel):
    estado_id: int
    nombre: str = Field(min_length=2, max_length=80)

    @field_validator("nombre")
    @classmethod
    def _nombre(cls, v: str) -> str:
        v = " ".join(v.strip().split())
        if not v:
            raise ValueError("nombre vacío")
        return v


# ---------- Acceso ----------

class LoginEntrada(BaseModel):
    usuario: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=1, max_length=128)


class CambiarPasswordEntrada(BaseModel):
    password_actual: str = Field(min_length=1, max_length=128)
    password_nuevo: str = Field(min_length=8, max_length=128)


class UsuarioEntrada(BaseModel):
    usuario: str = Field(min_length=3, max_length=30)
    nombre_completo: str = Field(min_length=3, max_length=120)
    rol: Rol
    password: str = Field(min_length=8, max_length=128)

    @field_validator("usuario")
    @classmethod
    def _cuenta(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.match(r"^[a-z0-9._-]{3,30}$", v):
            raise ValueError("cuenta inválida (3–30: a-z, 0-9, . _ -)")
        return v


class UsuarioActualizar(BaseModel):
    nombre_completo: Optional[str] = Field(default=None, min_length=3, max_length=120)
    rol: Optional[Rol] = None
    activo: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


# ---------- Salida ----------

class ErrorSalida(BaseModel):
    codigo: str
    mensaje: str
    detalle: list[str] = []
