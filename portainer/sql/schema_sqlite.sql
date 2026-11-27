-- =====================================================================
-- Sistema de Control de Inventario y Trazabilidad — Motores Parsun
-- Esquema SQLite (ejecución real). Diseño: docs/01_modelo_datos.md
-- Ejecutar:  sqlite3 parsun.db < sql/schema_sqlite.sql
-- Nota: PRAGMA foreign_keys se activa en cada conexión (app/db.py);
--       se incluye aquí para ejecución desde la CLI de sqlite3.
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ============ CATÁLOGO GEOGRÁFICO ============
CREATE TABLE geo_estado (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL UNIQUE
);

CREATE TABLE geo_municipio (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    estado_id INTEGER NOT NULL REFERENCES geo_estado(id) ON DELETE RESTRICT,
    nombre    TEXT NOT NULL,
    UNIQUE (estado_id, nombre)
);

-- ============ CONSEJOS DEL PODER POPULAR PESQUERO ============
CREATE TABLE conppa (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre       TEXT NOT NULL UNIQUE,
    codigo       TEXT UNIQUE,
    municipio_id INTEGER REFERENCES geo_municipio(id) ON DELETE RESTRICT,
    creado_en    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============ BENEFICIARIOS ============
CREATE TABLE beneficiario (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre_razon_social TEXT NOT NULL,
    cedula_rif          TEXT NOT NULL UNIQUE,
    tipo                TEXT NOT NULL DEFAULT 'NATURAL'
                       CHECK (tipo IN ('NATURAL', 'JURIDICO')),
    sexo                TEXT CHECK (sexo IS NULL OR sexo IN ('M', 'F')),
    edad                INTEGER,                   -- años cumplidos (1–120)
    conppa_id           INTEGER REFERENCES conppa(id) ON DELETE SET NULL,
    municipio_id        INTEGER NOT NULL REFERENCES geo_municipio(id) ON DELETE RESTRICT,
    telefono            TEXT,
    direccion           TEXT,
    creado_en           TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX ix_beneficiario_conppa    ON beneficiario(conppa_id);
CREATE INDEX ix_beneficiario_municipio ON beneficiario(municipio_id);
CREATE INDEX ix_beneficiario_nombre    ON beneficiario(nombre_razon_social);

-- ============ ACTA DE ENTREGA ============
CREATE TABLE acta_entrega (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_acta   TEXT NOT NULL UNIQUE,
    fecha_acta    TEXT NOT NULL
                  CHECK (fecha_acta GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    lugar         TEXT,
    recibido_por  TEXT,
    observaciones TEXT,
    creado_en     TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ============ MOTOR (FICHA DEL EQUIPO) ============
CREATE TABLE motor (
    serial            TEXT PRIMARY KEY
                      CHECK (serial = trim(serial) AND length(serial) >= 3),
    modelo            TEXT NOT NULL,
    cantidad          INTEGER NOT NULL DEFAULT 1 CHECK (cantidad >= 1),
    fecha_compra      TEXT NOT NULL
                      CHECK (fecha_compra GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    fecha_entrada     TEXT NOT NULL
                      CHECK (fecha_entrada GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    fecha_salida      TEXT
                      CHECK (fecha_salida IS NULL
                             OR fecha_salida GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    estado            TEXT NOT NULL DEFAULT 'DISPONIBLE'
                      CHECK (estado IN ('DISPONIBLE', 'ASIGNADO', 'ENTREGADO')),
    ubicacion_fisica  TEXT NOT NULL DEFAULT 'RESGUARDO'
                      CHECK (ubicacion_fisica IN ('RESGUARDO', 'ALMACEN', 'ENTREGADO')),
    beneficiario_id   INTEGER REFERENCES beneficiario(id) ON DELETE RESTRICT,
    conppa_id         INTEGER REFERENCES conppa(id) ON DELETE RESTRICT,
    acta_id           INTEGER REFERENCES acta_entrega(id) ON DELETE RESTRICT,
    -- FASE 8: tipo de pata del motor (sólo en ingreso; NULL en filas previas)
    pata              TEXT CHECK (pata IS NULL OR pata IN ('CORTA', 'LARGA')),
    notas             TEXT,
    -- FASE 10: datos del CSV RELACION DE MOTORES que el esquema no tenía
    marca             TEXT,
    origen            TEXT,
    tipo_financiamiento TEXT,
    factura           TEXT,
    creado_en         TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    actualizado_en    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    -- R2: coherencia de fechas
    CHECK (fecha_compra <= fecha_entrada),
    CHECK (fecha_salida IS NULL OR fecha_entrada <= fecha_salida),
    -- R6: ENTREGADO ⇔ fecha_salida ⇔ acta ⇔ ubicacion ENTREGADO
    CHECK ((estado = 'ENTREGADO') = (fecha_salida IS NOT NULL)),
    CHECK ((estado = 'ENTREGADO') = (acta_id IS NOT NULL)),
    CHECK ((estado = 'ENTREGADO') = (ubicacion_fisica = 'ENTREGADO')),
    -- R3: estado ≠ DISPONIBLE exige beneficiario y/o CONPPA
    CHECK (estado = 'DISPONIBLE' OR beneficiario_id IS NOT NULL OR conppa_id IS NOT NULL)
);
CREATE INDEX ix_motor_estado_ubicacion ON motor(estado, ubicacion_fisica);
CREATE INDEX ix_motor_beneficiario      ON motor(beneficiario_id);
CREATE INDEX ix_motor_conppa            ON motor(conppa_id);
CREATE INDEX ix_motor_acta              ON motor(acta_id);
CREATE INDEX ix_motor_modelo            ON motor(modelo);
CREATE INDEX ix_motor_fecha_entrada     ON motor(fecha_entrada);
CREATE INDEX ix_motor_fecha_salida      ON motor(fecha_salida);

-- ============ BITÁCORA DE TRAZABILIDAD ============
CREATE TABLE evento_trazabilidad (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    serial             TEXT NOT NULL REFERENCES motor(serial) ON DELETE CASCADE,
    tipo               TEXT NOT NULL
                       CHECK (tipo IN ('REGISTRO', 'TRASLADO', 'ASIGNACION', 'LIBERACION',
                                       'ENTREGA', 'ANULACION_ENTREGA', 'EDICION')),
    estado_anterior    TEXT,
    estado_nuevo       TEXT NOT NULL,
    ubicacion_anterior TEXT,
    ubicacion_nueva    TEXT NOT NULL,
    beneficiario_id    INTEGER,
    conppa_id          INTEGER,
    acta_id            INTEGER,
    motivo             TEXT,
    actor              TEXT,
    fecha_hora         TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX ix_trazabilidad_serial_fecha ON evento_trazabilidad(serial, fecha_hora);
CREATE INDEX ix_trazabilidad_tipo         ON evento_trazabilidad(tipo);
CREATE INDEX ix_trazabilidad_fecha        ON evento_trazabilidad(fecha_hora);

-- ============ CONTROL DE ACCESO (docs/05_roles_acceso.md) ============
CREATE TABLE usuario (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario          TEXT NOT NULL UNIQUE
                     CHECK (usuario = lower(trim(usuario))),
    nombre_completo  TEXT NOT NULL,
    hash_password    TEXT NOT NULL
                     CHECK (hash_password LIKE 'pbkdf2$%'),
    rol              TEXT NOT NULL CHECK (rol IN ('ADMIN', 'OPERADOR')),
    activo           INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    debe_cambiar_pwd INTEGER NOT NULL DEFAULT 0 CHECK (debe_cambiar_pwd IN (0, 1)),
    ultimo_acceso    TEXT,
    creado_en        TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    actualizado_en   TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX ix_usuario_rol ON usuario(rol);

CREATE TABLE sesion (
    token_hash TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuario(id) ON DELETE CASCADE,
    ip         TEXT,
    creada_en  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    expira_en  TEXT NOT NULL
);
CREATE INDEX ix_sesion_usuario ON sesion(usuario_id);
CREATE INDEX ix_sesion_expira  ON sesion(expira_en);

-- ============ VISTA DE LECTURA ============
CREATE VIEW v_motor AS
SELECT m.serial,
       m.modelo,
       m.cantidad,
       m.estado,
       m.ubicacion_fisica,
       m.fecha_compra, m.fecha_entrada, m.fecha_salida,
       m.marca,
       m.origen,
       m.tipo_financiamiento,
       m.factura,
       m.pata,
       m.notas,
       b.id                     AS beneficiario_id,
       b.nombre_razon_social    AS beneficiario_nombre,
       b.cedula_rif             AS beneficiario_cedula,
       b.sexo                   AS beneficiario_sexo,
       b.edad                   AS beneficiario_edad,
       c.id                     AS conppa_id,
       c.nombre                 AS conppa_nombre,
       gm.nombre                AS municipio,
       ge.nombre                AS estado_geo,
       a.numero_acta,
       a.fecha_acta,
       (SELECT COUNT(*) FROM evento_trazabilidad t WHERE t.serial = m.serial) AS eventos
FROM motor m
LEFT JOIN beneficiario  b  ON b.id  = m.beneficiario_id
LEFT JOIN conppa        c  ON c.id  = m.conppa_id
LEFT JOIN geo_municipio gm ON gm.id = COALESCE(b.municipio_id, c.municipio_id)
LEFT JOIN geo_estado    ge ON ge.id = gm.estado_id
LEFT JOIN acta_entrega  a  ON a.id  = m.acta_id;
