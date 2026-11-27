"""Conexión SQLite e inicialización idempotente (esquema + seeds + admin).

PRAGMA foreign_keys=ON es obligatorio en cada conexión (SQLite lo desactiva).
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import seguridad

RUTA_RAIZ = Path(__file__).resolve().parent.parent
RUTA_BD = Path(os.environ.get("PARSUN_DB", RUTA_RAIZ / "parsun.db"))


def conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(RUTA_BD)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaccion() -> Iterator[sqlite3.Connection]:
    """Todo cambio de dominio ocurre dentro de aquí: commit o rollback atómico."""
    conn = conectar()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Crea esquema y semillas si faltan. Idempotente (arranque y tests)."""
    conn = conectar()
    try:
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='usuario'"
        ).fetchone() is None:
            conn.executescript((RUTA_RAIZ / "sql" / "schema_sqlite.sql").read_text(encoding="utf-8"))
        if conn.execute("SELECT COUNT(*) AS n FROM geo_estado").fetchone()["n"] == 0:
            conn.executescript((RUTA_RAIZ / "sql" / "seed_estados.sql").read_text(encoding="utf-8"))
        if conn.execute("SELECT COUNT(*) AS n FROM usuario").fetchone()["n"] == 0:
            conn.execute(
                """INSERT INTO usuario (usuario, nombre_completo, hash_password, rol, debe_cambiar_pwd)
                   VALUES (?, ?, ?, ?, 1)""",
                ("admin", "Administrador", seguridad.hash_password("admin12345"), "ADMIN"),
            )
        # Migraciones in-place de BDs antiguas: columna nueva + refresco de v_motor
        refrescar_vista = False
        columnas = {f["name"] for f in conn.execute("PRAGMA table_info(motor)")}
        if "pata" not in columnas:
            conn.execute(
                "ALTER TABLE motor ADD COLUMN pata TEXT "
                "CHECK (pata IS NULL OR pata IN ('CORTA', 'LARGA'))"
            )
            refrescar_vista = True
        columnas_ben = {f["name"] for f in conn.execute("PRAGMA table_info(beneficiario)")}
        faltaba_edad = "edad" not in columnas_ben
        fecha_obsoleta = "fecha_nacimiento" in columnas_ben  # residuo del cambio de diseño
        if faltaba_edad:
            conn.execute("ALTER TABLE beneficiario ADD COLUMN edad INTEGER")
        if faltaba_edad or fecha_obsoleta:
            refrescar_vista = True
        if refrescar_vista:
            esquema = (RUTA_RAIZ / "sql" / "schema_sqlite.sql").read_text(encoding="utf-8")
            conn.executescript(
                "DROP VIEW IF EXISTS v_motor;\n"
                + esquema[esquema.index("CREATE VIEW v_motor"):]
            )
            if fecha_obsoleta:
                conn.execute("ALTER TABLE beneficiario DROP COLUMN fecha_nacimiento")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
