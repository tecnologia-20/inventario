"""PDF tamaño carta (Letter) con fpdf2 — docs/06.

Estética de impresión: papel blanco con la gama de azules institucionales;
cabecera repetida con logo FONPESCA y metadatos, pie con `Página N/M` y
"Datos exactos — fuente: parsun.db". Gráficos dibujados con primitivas
vectoriales de fpdf2 (rect/polygon/line) para rotular cada barra/rebanada
con su n y %.

Migración de ReportLab a fpdf2 (pedido 2026-10-13) conservando el contrato
de docs/06 §7: cartas 612×792, logo embebido como `/Image` y texto
extraíble como literales `(...)` en cp1252 con fuentes core (helvetica y
courier, sin TTF). El pie necesita el total de páginas y `FPDF.text()`
no admite el alias `{nb}`, así que cada documento se pinta dos veces: la
primera cuenta hojas y la segunda escribe el pie real.
"""
from __future__ import annotations

import math
from importlib.metadata import version as _version_paquete
from pathlib import Path
from typing import Any, Callable

from fpdf import FPDF

RUTA_LOGO = Path(__file__).resolve().parent.parent / "web" / "estaticos" / "logo_fonpesca.jpg"

# Paleta (docs/06 §6): blanco con azules de la identidad
AZUL_TITULO = (11, 61, 92)       # #0B3D5C
AZUL = (46, 109, 180)            # #2E6DB4
AZUL_CLARO = (77, 163, 255)      # #4DA3FF
AZUL_MUY_CLARO = (140, 200, 255)  # #8CC8FF
AZUL_PASTEL = (127, 179, 232)    # #7FB3E8
GRIS_GRID = (201, 209, 217)      # #C9D1D9
GRIS_TEXTO = (74, 85, 96)        # #4A5560
GRIS_FILA = (242, 246, 250)      # #F2F6FA
GRIS_PUNTO = (154, 165, 177)     # #9AA5B1
BLANCO = (255, 255, 255)
NEGRO = (0, 0, 0)
Color = tuple[int, int, int]

ANCHO, ALTO = 612.0, 792.0
MARGEN = 40.0
USABLE = ANCHO - 2 * MARGEN  # 532 pt
CONTENIDO_Y = 120.0          # inicio del marco de contenido (top-down)
LIMITE = 744.0               # ALTO − 48: techo del paginado

_VERSION_FPDF = _version_paquete("fpdf2")


def _pct(n: int, total: int) -> str:
    if not total:
        return "—"
    return f"{n / total * 100:.1f}".replace(".", ",") + "%"


def _cortar(texto: str, maximo: int) -> str:
    return texto if len(texto) <= maximo else texto[: maximo - 1] + "…"


def _techo(valor: float) -> float:
    """Múltiplo de 4 ≥ valor para que las etiquetas del eje Y sean enteras."""
    return max(4, math.ceil(valor / 4) * 4)


def _dimensiones_imagen(ruta: Path) -> tuple[float, float]:
    """Ancho y alto en píxeles de un JPEG (marcador SOF, sin dependencias)."""
    datos = ruta.read_bytes()
    i = 2
    while i < len(datos) - 9:
        if datos[i] != 0xFF:
            i += 1
            continue
        marca = datos[i + 1]
        if marca in (0xC0, 0xC1, 0xC2, 0xC3):
            alto = int.from_bytes(datos[i + 5:i + 7], "big")
            ancho = int.from_bytes(datos[i + 7:i + 9], "big")
            return float(ancho), float(alto)
        if marca in (0xD8, 0x01) or 0xD0 <= marca <= 0xD7:
            i += 2
            continue
        largo = int.from_bytes(datos[i + 2:i + 4], "big")
        if largo < 2:
            break
        i += 2 + largo
    return 1.0, 1.0


def _base_linea(tope: float, alto_linea: float, tam: float) -> float:
    """Línea de base del texto de una caja cuyo tope está en `tope`."""
    return tope + (alto_linea + tam * 0.5) / 2


# --------------------------------------------------------------------- doc

class _Doc(FPDF):
    """Carta con cabecera fija, pie `Página N/M` y metadatos fpdf2.

    `core_fonts_encoding` se fija en cp1252 para que guiones largos, puntos
    suspensivos y medio puntos (— … · ×) viajen dentro de WinAnsiEncoding
    y el extractor de `scripts/verificar_pdf.py` los recupere intactos.
    """

    def __init__(self, datos: dict[str, Any], total_paginas: int) -> None:
        super().__init__(format=(ANCHO, ALTO), unit="pt")
        self.core_fonts_encoding = "cp1252"
        self.datos = datos
        self.total_paginas = total_paginas
        self.set_margins(MARGEN, CONTENIDO_Y, MARGEN)
        self.set_auto_page_break(True, 48)
        self.set_title(datos["tipo"])
        self.set_author(datos["usuario"])
        self.set_creator("FONPESCA · Sistema Parsun")
        self.set_producer(f"fpdf2 {_VERSION_FPDF}")

    def normalize_text(self, text: str) -> str:
        """Codifica a cp1252; lo no codificable cae en `?` en vez de fallar."""
        try:
            return text.encode(self.core_fonts_encoding).decode("latin-1")
        except UnicodeEncodeError:
            return text.encode(self.core_fonts_encoding, errors="replace").decode("latin-1")

    def header(self) -> None:
        """Cabecera de cada hoja: logo, lema, tipo de reporte y filtros."""
        tx = MARGEN
        if RUTA_LOGO.exists():
            ancho_img, alto_img = _dimensiones_imagen(RUTA_LOGO)
            alto_logo = 46.0
            ancho_logo = alto_logo * ancho_img / max(alto_img, 1)
            self.image(str(RUTA_LOGO), x=MARGEN, y=30, w=ancho_logo, h=alto_logo)
            tx = MARGEN + ancho_logo + 10

        self.set_text_color(*AZUL_TITULO)
        self.set_font("helvetica", "B", 11)
        self.text(tx, 46, "SISTEMA DE CONTROL DE INVENTARIO Y TRAZABILIDAD")
        self.set_text_color(*GRIS_TEXTO)
        self.set_font("helvetica", "", 7.5)
        self.text(tx, 57, "Motores fuera de borda Parsun · FONPESCA")

        tipo = self.datos["tipo"]
        self.set_text_color(*AZUL)
        self.set_font("helvetica", "B", 12)
        self.text(ANCHO - MARGEN - self.get_string_width(tipo), 46, tipo)
        tam = "Tamaño carta (Letter · 215,9 × 279,4 mm)"
        self.set_text_color(*GRIS_TEXTO)
        self.set_font("helvetica", "", 7)
        self.text(ANCHO - MARGEN - self.get_string_width(tam), 57, tam)

        self.set_draw_color(*AZUL)
        self.set_line_width(1.1)
        self.line(MARGEN, 80, ANCHO - MARGEN, 80)
        self.set_text_color(*GRIS_TEXTO)
        self.set_font("helvetica", "", 7)
        self.text(MARGEN, 92, _cortar(f"Filtros aplicados: {self.datos['filtros_texto']}", 155))
        self.text(
            MARGEN, 103,
            f"Generado: {self.datos['generado']}   ·   Usuario: {self.datos['usuario']}"
            f"   ·   Registros: {self.datos['registros']}",
        )
        self.set_draw_color(*GRIS_GRID)
        self.set_line_width(0.5)
        self.line(MARGEN, 111, ANCHO - MARGEN, 111)

    def footer(self) -> None:
        """Pie de cada hoja: línea, nota de fuente y `Página N/M`."""
        self.set_draw_color(*GRIS_GRID)
        self.set_line_width(0.5)
        self.line(MARGEN, ALTO - 40, ANCHO - MARGEN, ALTO - 40)
        self.set_text_color(*GRIS_TEXTO)
        self.set_font("helvetica", "", 6.5)
        self.text(MARGEN, ALTO - 30, "Datos exactos — fuente: parsun.db")
        pagina = f"Página {self.page_no()} de {self.total_paginas}"
        self.text(ANCHO - MARGEN - self.get_string_width(pagina), ALTO - 30, pagina)


def _dos_pasos(pintar: Callable[[int], _Doc]) -> bytes:
    """Pinta una vez para contar hojas y otra con el pie `Página N/M` real."""
    primera = pintar(1)
    total = primera.page_no()
    if total == 1:
        return bytes(primera.output())
    return bytes(pintar(total).output())


# ------------------------------------------------------------- componentes

def _avanzar(doc: _Doc, y: float, necesario: float) -> float:
    """Salta de página si el bloque no cabe; devuelve el `y` de dibujo."""
    if y + necesario > LIMITE:
        doc.add_page()
        return CONTENIDO_Y
    return y


def _lineas(doc: _Doc, texto: str, ancho: float, tam: float,
            estilo: str, mono: bool) -> list[str]:
    """Parte `texto` en líneas por espacios; una palabra larga no se parte
    (se desborda como en ReportLab) para no romper cadenas como `ACTA-002-2026`."""
    doc.set_font("courier" if mono else "helvetica", estilo, tam)
    lineas: list[str] = []
    actual = ""
    for palabra in texto.split(" "):
        candidato = palabra if not actual else f"{actual} {palabra}"
        if not actual or doc.get_string_width(candidato) <= ancho:
            actual = candidato
        else:
            lineas.append(actual)
            actual = palabra
    lineas.append(actual)
    return lineas


def _cortar_ancho(doc: _Doc, texto: str, maximo: float) -> str:
    """Acorta `texto` con `…` hasta que quepa en `maximo` pt (fuente activa)."""
    if doc.get_string_width(texto) <= maximo:
        return texto
    corto = texto
    while corto and doc.get_string_width(f"{corto}…") > maximo:
        corto = corto[:-1]
    return f"{corto}…" if corto else ""


def _parrafo(doc: _Doc, y: float, texto: str, *, tam: float, alto_linea: float,
             color: Color, estilo: str = "", antes: float = 0.0,
             despues: float = 0.0, ancho: float = USABLE, x: float = MARGEN,
             reserva: float = 0.0) -> float:
    """Párrafo con ajuste de línea; devuelve el `y` posterior al bloque.

    `reserva` deja sitio (keep-with-next) para el elemento siguiente: si no
    cabe, el párrafo salta de página entero en lugar de quedar huérfano.
    """
    env = _lineas(doc, texto, ancho, tam, estilo, False)
    alto = antes + alto_linea * len(env) + despues
    y = _avanzar(doc, y, alto + reserva)
    doc.set_text_color(*color)
    for i, linea in enumerate(env):
        if linea:
            doc.set_font("helvetica", estilo, tam)
            doc.text(x, _base_linea(y + antes + i * alto_linea, alto_linea, tam), linea)
    return y + alto


def _titulo(doc: _Doc, y: float, texto: str, *, reserva: float = 0.0) -> float:
    """Título de sección (9.5 pt negrita azul, antes 10 / después 4)."""
    return _parrafo(doc, y, texto, tam=9.5, alto_linea=11, color=AZUL_TITULO,
                    estilo="B", antes=10, despues=4, reserva=reserva)


def _mini(doc: _Doc, y: float, texto: str, *, ancho: float = USABLE,
          x: float = MARGEN, reserva: float = 0.0) -> float:
    """Mini-título de bloque (8 pt negrita azul, antes 6 / después 3)."""
    return _parrafo(doc, y, texto, tam=8, alto_linea=10, color=AZUL_TITULO,
                    estilo="B", antes=6, despues=3, ancho=ancho, x=x,
                    reserva=reserva)


def _aviso(doc: _Doc, y: float, texto: str) -> float:
    """Aviso en cursiva gris (9 pt) para conjuntos vacíos."""
    return _parrafo(doc, y, texto, tam=9, alto_linea=12, color=GRIS_TEXTO,
                    estilo="I", antes=8)


# --------------------------------------------------------------- tablas

def _tabla_pdf(
    doc: _Doc,
    y: float,
    encabezados: list[str],
    filas: list[list[str]],
    anchos: list[float],
    *,
    alineaciones: list[str] | None = None,
    columnas_mono: set[int] | None = None,
    negrita_ultima: bool = False,
    fondo_ultima: Color | None = None,
    rayar_ultima: bool = True,
    pad_x: float = 2.0,
    pad_y: float = 1.6,
    tam_dato: float = 6.0,
    tam_enc: float = 6.2,
    alto_linea: float = 7.0,
    x: float = MARGEN,
) -> float:
    """Tabla paginable con encabezado repetido (equivale a `Table` de ReportLab)."""
    alineas = alineaciones or ["L"] * len(anchos)
    mono = columnas_mono or set()

    def envolturas(celdas: list[str], tam: float, estilo: str) -> list[list[str]]:
        return [
            _lineas(doc, celda, anchos[i] - 2 * pad_x, tam, estilo,
                    i in mono and estilo != "B")
            for i, celda in enumerate(celdas)
        ]

    def pintar(y0: float, celdas: list[str], envs: list[list[str]], *,
               fondo: Color | None, estilo: str, tam: float,
               color: Color) -> float:
        alto = 2 * pad_y + alto_linea * max(len(e) for e in envs)
        if fondo:
            doc.set_fill_color(*fondo)
            doc.rect(x, y0, sum(anchos), alto, "F")
        doc.set_draw_color(*GRIS_GRID)
        doc.set_line_width(0.3)
        xi = x
        for i, ancho_col in enumerate(anchos):
            doc.rect(xi, y0, ancho_col, alto, "D")
            es_mono = i in mono and estilo != "B"
            doc.set_font("courier" if es_mono else "helvetica", estilo, tam)
            doc.set_text_color(*color)
            ancho_disp = ancho_col - 2 * pad_x
            for li, linea in enumerate(envs[i]):
                if not linea:
                    continue
                ancho_txt = doc.get_string_width(linea)
                if alineas[i] == "R":
                    tx = xi + pad_x + max(0.0, ancho_disp - ancho_txt)
                elif alineas[i] == "C":
                    tx = xi + max(0.0, (ancho_col - ancho_txt) / 2)
                else:
                    tx = xi + pad_x
                tope = y0 + pad_y + li * alto_linea
                doc.text(tx, _base_linea(tope, alto_linea, tam), linea)
            xi += ancho_col
        return y0 + alto

    def encabezado(y0: float) -> float:
        envs = envolturas(encabezados, tam_enc, "B")
        alto = 2 * pad_y + alto_linea * max(len(e) for e in envs)
        y1 = _avanzar(doc, y0, alto)
        return pintar(y1, encabezados, envs, fondo=AZUL_TITULO, estilo="B",
                      tam=tam_enc, color=BLANCO)

    if encabezados:
        y = encabezado(y)
    for indice, fil in enumerate(filas):
        ultima = indice == len(filas) - 1
        estilo = "B" if negrita_ultima and ultima else ""
        envs = envolturas(fil, tam_dato, estilo)
        alto = 2 * pad_y + alto_linea * max(len(e) for e in envs)
        if y + alto > LIMITE:
            doc.add_page()
            y = CONTENIDO_Y
            if encabezados:
                y = encabezado(y)
        fondo: Color | None = None
        if ultima and fondo_ultima:
            fondo = fondo_ultima
        elif indice % 2 == 1 and (rayar_ultima or not ultima):
            fondo = GRIS_FILA
        y = pintar(y, fil, envs, fondo=fondo, estilo=estilo, tam=tam_dato,
                   color=NEGRO)
    return y


def _alto_grupos_pdf(grupos: list[dict]) -> float:
    """Alto de una subtabla de subtotales (título + una línea por fila)."""
    return 10.6 * (len(grupos) + 2)


def _tabla_grupos_pdf(doc: _Doc, x: float, y: float, titulo: str,
                      grupos: list[dict], total: int, ancho: float) -> float:
    """Subtabla: fila-título a todo el ancho + n y % alineados a la derecha."""
    anchos = [ancho * 0.5, ancho * 0.25, ancho * 0.25]
    filas = [[g["valor"] or "(sin dato)", str(g["n"]), _pct(g["n"], total)]
             for g in grupos]
    filas.append(["TOTAL", str(total), "100%"])
    alto_titulo = 10.6
    doc.set_fill_color(*AZUL)
    doc.rect(x, y, ancho, alto_titulo, "F")
    doc.set_draw_color(*GRIS_GRID)
    doc.set_line_width(0.3)
    doc.rect(x, y, ancho, alto_titulo, "D")
    doc.set_text_color(*BLANCO)
    doc.set_font("helvetica", "B", 6.2)
    doc.text(x + 3, _base_linea(y, alto_titulo, 6.2), titulo)
    y += alto_titulo
    return _tabla_pdf(doc, y, [], filas, anchos,
                      alineaciones=["L", "R", "R"], negrita_ultima=True,
                      rayar_ultima=False, pad_x=3.0, pad_y=1.8,
                      tam_dato=6.4, x=x)


def _tarjetas_pdf(doc: _Doc, y: float, titulos: list[str],
                  cifras: list[str], anchos: list[float]) -> float:
    """Resumen en tarjetas: rótulos sobre azul y cifras grandes (R2/R3)."""
    alto_enc, alto_cifra = 17.0, 26.0
    y = _avanzar(doc, y, alto_enc + alto_cifra)
    doc.set_draw_color(*GRIS_GRID)
    doc.set_line_width(0.4)
    doc.set_fill_color(*AZUL)
    doc.rect(MARGEN, y, sum(anchos), alto_enc, "F")
    doc.set_text_color(*BLANCO)
    doc.set_font("helvetica", "B", 6.2)
    xi = MARGEN
    for i, texto in enumerate(titulos):
        doc.rect(xi, y, anchos[i], alto_enc, "D")
        doc.text(xi + (anchos[i] - doc.get_string_width(texto)) / 2,
                 _base_linea(y, alto_enc, 6.2), texto)
        xi += anchos[i]
    y += alto_enc
    doc.set_fill_color(*GRIS_FILA)
    doc.rect(MARGEN, y, sum(anchos), alto_cifra, "F")
    doc.set_text_color(*AZUL_TITULO)
    doc.set_font("helvetica", "B", 13)
    xi = MARGEN
    for i, texto in enumerate(cifras):
        doc.rect(xi, y, anchos[i], alto_cifra, "D")
        doc.text(xi + (anchos[i] - doc.get_string_width(texto)) / 2,
                 _base_linea(y, alto_cifra, 13), texto)
        xi += anchos[i]
    return y + alto_cifra


# ------------------------------------------------------------- gráficos

def _barras_pdf(
    doc: _Doc,
    y: float,
    etiquetas: list[str],
    series: list[tuple[str, list[int], Color]],
    ancho: float,
    alto: float,
    base_pct: int,
    *,
    x: float = MARGEN,
) -> float:
    """Barras verticales de una o dos series rotuladas `n (p%)`. Dibuja la
    caja en `(x, y)` y devuelve el `y` posterior. fpdf2 no rota texto: las
    etiquetas del eje X se acortan con `…` si no caben en su sector."""
    n = len(etiquetas)
    if not n:
        doc.set_text_color(*GRIS_TEXTO)
        doc.set_font("helvetica", "I", 7)
        doc.text(x + 6, y + alto / 2, "Sin datos")
        return y + alto
    mi, md, ms, mi2 = 24.0, 4.0, 14.0, 36.0  # márgenes interno izq/der, sup, inf
    w = ancho - mi - md
    h = alto - ms - mi2
    escala = _techo(max(max(valores) for _, valores, _ in series))

    # rejilla + etiquetas del eje Y
    doc.set_draw_color(*GRIS_GRID)
    doc.set_line_width(0.3)
    doc.set_text_color(*GRIS_TEXTO)
    doc.set_font("helvetica", "", 5)
    for i in range(5):
        gy = y + alto - ms - h * i / 4
        doc.line(x + mi, gy, x + mi + w, gy)
        rotulo = str(int(escala * i / 4))
        doc.text(x + mi - 3 - doc.get_string_width(rotulo), gy + 1.6, rotulo)

    # ejes
    doc.set_draw_color(*GRIS_TEXTO)
    doc.set_line_width(0.6)
    doc.line(x + mi, y + alto - ms, x + mi, y + alto - ms - h)
    doc.line(x + mi, y + alto - ms, x + mi + w, y + alto - ms)

    # leyenda (si hay dos series: H/M)
    if len(series) > 1:
        lx = x + mi + 4
        doc.set_font("helvetica", "", 5.5)
        for nombre, _, color in series:
            doc.set_fill_color(*color)
            doc.rect(lx, y + 2, 7, 7, "F")
            doc.set_text_color(*GRIS_TEXTO)
            doc.text(lx + 10, y + 8, nombre)
            lx += 16 + len(nombre) * 2.6

    ns = len(series)
    hueco = w / n
    barra = hueco * 0.62 / ns
    for j, (_, valores, color) in enumerate(series):
        for i, v in enumerate(valores):
            bx = x + mi + i * hueco + hueco * 0.19 + j * barra
            alto_barra = h * v / escala
            doc.set_fill_color(*color)
            doc.rect(bx, y + alto - ms - alto_barra, barra, alto_barra, "F")
            if v == 0:
                continue
            texto = (f"{v} ({_pct(v, base_pct)})" if ns == 1 and hueco >= 34
                     else str(v))
            if alto_barra >= 7 and (not ns == 1 or hueco >= 16):
                doc.set_text_color(*AZUL_TITULO)
                doc.set_font("helvetica", "B" if ns == 1 else "", 4.9)
                ancho_txt = doc.get_string_width(texto)
                doc.text(bx + barra / 2 - ancho_txt / 2,
                         y + alto - ms - alto_barra - 2, texto)

    # etiquetas del eje X (centradas y acortadas al ancho del sector)
    doc.set_text_color(*GRIS_TEXTO)
    doc.set_font("helvetica", "", 5)
    for i, etiqueta in enumerate(etiquetas):
        centro = x + mi + i * hueco + hueco / 2
        rotulo = _cortar_ancho(doc, etiqueta, hueco - 2)
        doc.text(centro - doc.get_string_width(rotulo) / 2,
                 y + alto - ms + 3, rotulo)
    return y + alto


def _torta_pdf(doc: _Doc, y: float, etiquetas: list[str], valores: list[int],
               ancho: float, alto: float, *, x: float = MARGEN) -> float:
    """Torta (rebanadas poligonales) con leyenda rotulada `n (p%)`."""
    total = sum(valores)
    if not total:
        doc.set_text_color(*GRIS_TEXTO)
        doc.set_font("helvetica", "I", 7)
        doc.text(x + 6, y + alto / 2, "Sin datos")
        return y + alto
    lado = min(alto - 6, ancho * 0.46)
    cx = x + 6 + lado / 2
    cy = y + lado / 2 + 3
    paleta = [AZUL, AZUL_CLARO, AZUL_MUY_CLARO, AZUL_TITULO, AZUL_PASTEL, GRIS_PUNTO]
    doc.set_draw_color(*BLANCO)
    doc.set_line_width(1)
    girado = 0.0  # ángulos horario-cumulados desde el norte (como el wedge de ReportLab)
    for i, valor in enumerate(valores):
        amplitud = 360 * valor / total
        puntos = [(cx, cy)]
        pasos = max(8, math.ceil(amplitud / 4))
        for k in range(pasos + 1):
            ang = math.radians(girado + amplitud * k / pasos)
            puntos.append((cx + (lado / 2) * math.sin(ang),
                           cy - (lado / 2) * math.cos(ang)))
        doc.set_fill_color(*paleta[i % len(paleta)])
        doc.polygon(puntos, style="DF")
        girado += amplitud

    # leyenda: nombre · n (p%)
    disponible = ancho - (6 + lado + 8)
    for i, (etiqueta, valor) in enumerate(zip(etiquetas, valores)):
        fila = y + 4 + 18 * i
        doc.set_fill_color(*paleta[i % len(paleta)])
        doc.rect(x + 6 + lado + 8, fila, 7, 7, "F")
        doc.set_text_color(*NEGRO)
        doc.set_font("helvetica", "B", 5.4)
        texto = _cortar(etiqueta, max(4, int((disponible - 12) / 2.7)))
        doc.text(x + 6 + lado + 18, fila + 1.5, texto)  # línea base junto al cuadro
        doc.set_text_color(*GRIS_TEXTO)
        doc.set_font("helvetica", "", 5.4)
        doc.text(x + 6 + lado + 18, fila + 9, f"{valor} ({_pct(valor, total)})")
    return y + alto


# ------------------------------------------------------------- R1 · exactos

def _geografia(m: dict) -> str:
    municipio = m["municipio"] or ""
    estado = m["estado_geo"] or ""
    if municipio and estado:
        return f"{municipio} ({estado})"
    return municipio or estado or "—"


_ANCHOS_R1 = [44, 40, 20, 38, 38, 38, 46, 46, 52, 40, 36, 42, 50]  # 530 ≤ 532
_ENC_R1 = ["Serial", "Modelo", "Cant.", "F. compra", "F. entrada", "F. salida",
           "Estado", "Ubicación", "Beneficiario", "Cédula/RIF", "CONPPA",
           "Municipio / Estado", "Acta"]
_ALIN_R1 = ["L", "L", "R", "C", "C", "C", "L", "L", "L", "L", "L", "L", "L"]


def build_inventario_pdf(datos: dict[str, Any]) -> bytes:
    """R1 — tabla exacta del filtro + subtotales por estado/ubicación."""
    return _dos_pasos(lambda total: _pintar_inventario(datos, total))


def _pintar_inventario(datos: dict[str, Any], total_paginas: int) -> _Doc:
    doc = _Doc(datos, total_paginas)
    doc.add_page()
    y = CONTENIDO_Y
    items: list[dict] = datos["items"]
    if not items:
        return _aviso_retorno(doc, y, "Sin registros para el filtro aplicado.")
    filas = [[
        m["serial"], m["modelo"] or "", str(m["cantidad"]),
        m["fecha_compra"] or "—", m["fecha_entrada"] or "—", m["fecha_salida"] or "—",
        m["estado"], m["ubicacion_fisica"], m["beneficiario_nombre"] or "—",
        m["beneficiario_cedula"] or "—", m["conppa_nombre"] or "—",
        _geografia(m), m["numero_acta"] or "—",
    ] for m in items]
    y = _tabla_pdf(doc, y, _ENC_R1, filas, _ANCHOS_R1,
                   alineaciones=_ALIN_R1, columnas_mono={0})
    y += 12
    grupos_izq: list[dict] = datos["subtotales_estado"]
    grupos_der: list[dict] = datos["subtotales_ubicacion"]
    alto_grupos = max(_alto_grupos_pdf(grupos_izq), _alto_grupos_pdf(grupos_der))
    y = _mini(doc, y, "Subtotales", reserva=alto_grupos)
    y_izq = _tabla_grupos_pdf(doc, MARGEN, y, "Por estado", grupos_izq,
                              datos["registros"], 258)
    y_der = _tabla_grupos_pdf(doc, 314, y, "Por ubicación física", grupos_der,
                              datos["registros"], 258)
    y = max(y_izq, y_der) + 6
    _parrafo(doc, y, f"Total general: {datos['registros']} motores.",
             tam=8, alto_linea=10.5, color=NEGRO, estilo="B")
    return doc


def _aviso_retorno(doc: _Doc, y: float, texto: str) -> _Doc:
    """Aviso final para los casos vacíos (devuelve el documento ya pintado)."""
    _aviso(doc, y, texto)
    return doc


# ------------------------------------------------------------ R2 · entregas

_ENC_HM = ["Estado geográfico", "Hombres", "%", "Mujeres", "%", "Total", "%"]
_ALIN_HM = ["L", "R", "R", "R", "R", "R", "R"]
_ANCHOS_HM = [152, 62, 58, 62, 58, 62, 78]


def _filas_hm(geo: list[dict], base: int) -> list[list[str]]:
    """Filas H/M por Estado geográfico con fila TOTAL al final."""
    filas = [[g["valor"], str(g["hombres"]), _pct(g["hombres"], base),
              str(g["mujeres"]), _pct(g["mujeres"], base),
              str(g["n"]), _pct(g["n"], base)] for g in geo]
    filas.append(["TOTAL", str(sum(g["hombres"] for g in geo)),
                  _pct(sum(g["hombres"] for g in geo), base),
                  str(sum(g["mujeres"] for g in geo)),
                  _pct(sum(g["mujeres"] for g in geo), base),
                  str(base), "100%"])
    return filas


def build_entregas_pdf(datos: dict[str, Any]) -> bytes:
    """R2 — barras (mes/modelo/CONPPA), barras H/M por Estado geográfico,
    tortas (estado/ubicación/sexo) y tabla de detalle exacto con totales."""
    return _dos_pasos(lambda total: _pintar_entregas(datos, total))


def _pintar_entregas(datos: dict[str, Any], total_paginas: int) -> _Doc:
    doc = _Doc(datos, total_paginas)
    doc.add_page()
    y = CONTENIDO_Y
    registros = datos["registros"]
    contexto = datos["contexto_total"]

    # resumen
    y = _tarjetas_pdf(
        doc, y,
        ["Entregas registradas", "Motores en el filtro", "% entregados"],
        [str(registros), str(contexto), _pct(registros, contexto)],
        [177, 177, 178],
    )

    if registros:
        # 1. por mes
        y = _titulo(doc, y, "Entregas por mes", reserva=105)
        y = _barras_pdf(doc, y, [m["valor"] or "—" for m in datos["por_mes"]],
                        [("Entregas", [m["n"] for m in datos["por_mes"]], AZUL)],
                        USABLE, 105, registros)

        # 2. por modelo y por CONPPA (dos columnas)
        y = _avanzar(doc, y, 19 + 105)
        y_izq = _mini(doc, y, "Entregas por modelo", ancho=252, x=MARGEN)
        y_der = _mini(doc, y, "Entregas por CONPPA", ancho=258, x=298)
        yb = max(y_izq, y_der)
        _barras_pdf(doc, yb, [str(g["valor"]) for g in datos["por_modelo"]],
                    [("Entregas", [g["n"] for g in datos["por_modelo"]], AZUL_CLARO)],
                    258, 105, registros, x=MARGEN)
        _barras_pdf(doc, yb, [str(g["valor"]) for g in datos["por_conppa"]],
                    [("Entregas", [g["n"] for g in datos["por_conppa"]], AZUL_CLARO)],
                    258, 105, registros, x=298)
        y = yb + 105

        # 3. Estado geográfico con desglose hombres/mujeres (req. 7)
        geo = datos["por_geo_hm"]
        y = _titulo(doc, y,
                    "Entregas por Estado geográfico — desglose de hombres y mujeres",
                    reserva=145)
        y = _barras_pdf(doc, y, [str(g["valor"]) for g in geo],
                        [("Hombres", [g["hombres"] for g in geo], AZUL),
                         ("Mujeres", [g["mujeres"] for g in geo], AZUL_MUY_CLARO)],
                        USABLE, 145, registros)
        y = _tabla_pdf(doc, y, _ENC_HM, _filas_hm(geo, registros), _ANCHOS_HM,
                       alineaciones=_ALIN_HM, negrita_ultima=True)
    else:
        y = _aviso(doc, y, "Sin entregas para el filtro aplicado.")

    # 4. tortas del contexto filtrado
    if contexto:
        y = _titulo(doc, y, "Distribución actual del filtro", reserva=119)
        tortas = (("Estado actual", datos["contexto_estado"]),
                  ("Ubicación física", datos["contexto_ubicacion"]),
                  ("Sexo del beneficiario", datos["contexto_sexo"]))
        yb = y
        for (titulo, _), x_t in zip(tortas, (MARGEN, 217.0, 394.0)):
            yb = max(yb, _mini(doc, y, titulo, ancho=170, x=x_t))
        for (_, grupos), x_t in zip(tortas, (MARGEN, 217.0, 394.0)):
            _torta_pdf(doc, yb,
                       [str(g["valor"] or "(sin dato)") for g in grupos],
                       [g["n"] for g in grupos], 170, 100, x=x_t)
        y = yb + 100

    # 5. detalle exacto con totales
    y = _titulo(doc, y, "Detalle de entregas (datos exactos)", reserva=11)
    filas = [[
        m["serial"], m["modelo"] or "", m["beneficiario_nombre"] or "—",
        m["beneficiario_sexo"] or "—", m["beneficiario_cedula"] or "—",
        m["conppa_nombre"] or "—", m["numero_acta"] or "—",
        m["fecha_salida"] or "—",
    ] for m in datos["detalle"]]
    filas.append([f"TOTAL · {registros} entregas", "", "", "", "", "", "", ""])
    _tabla_pdf(doc, y,
               ["Serial", "Modelo", "Beneficiario", "Sexo", "Cédula/RIF",
                "CONPPA", "Acta", "F. salida"],
               filas, [56, 58, 118, 30, 52, 86, 68, 64],
               alineaciones=["L", "L", "L", "C", "L", "L", "L", "C"],
               columnas_mono={0}, negrita_ultima=True, fondo_ultima=AZUL_MUY_CLARO)
    return doc


# ------------------------------------------------------- R3 · consolidado

def build_consolidado_pdf(datos: dict[str, Any]) -> bytes:
    """R3 — resumen filtrado, modelos disponibles, entregas por beneficiario,
    estados con barras agrupadas H/M (req. 7) y CONPPA con torta."""
    return _dos_pasos(lambda total: _pintar_consolidado(datos, total))


def _pintar_consolidado(datos: dict[str, Any], total_paginas: int) -> _Doc:
    doc = _Doc(datos, total_paginas)
    doc.add_page()
    y = CONTENIDO_Y
    registros = datos["registros"]
    resumen = datos["resumen"]
    entregados = resumen["entregados"]

    # resumen de inventario en tarjetas
    y = _tarjetas_pdf(
        doc, y,
        ["Motores en el filtro", "Disponibles", "Asignados", "Entregados"],
        [str(registros), str(resumen["disponibles"]), str(resumen["asignados"]),
         str(entregados)],
        [133, 133, 133, 133],
    )

    if not registros:
        return _aviso_retorno(doc, y, "Sin registros para el filtro aplicado.")

    # 1. modelos disponibles
    y = _titulo(doc, y, "Modelos disponibles", reserva=11)
    filas = [[m["modelo"], str(m["total"]), str(m["disponible"]),
              _pct(m["disponible"], m["total"])] for m in datos["modelos"]]
    total_unidades = sum(m["total"] for m in datos["modelos"])
    total_disp = sum(m["disponible"] for m in datos["modelos"])
    filas.append(["TOTAL", str(total_unidades), str(total_disp),
                  _pct(total_disp, total_unidades)])
    y = _tabla_pdf(doc, y, ["Modelo", "Total", "Disponibles", "% disponible"],
                   filas, [220, 100, 104, 108],
                   alineaciones=["L", "R", "R", "R"], negrita_ultima=True)

    if not entregados:
        return _aviso_retorno(doc, y, "Sin entregas para el filtro aplicado.")

    # 2. entregas por beneficiario
    y = _titulo(doc, y, "Entregas por beneficiario", reserva=11)
    filas = [[b["valor"], b["cedula"] or "—", b["conppa"], b["estado_geo"],
              str(b["n"]), _pct(b["n"], entregados)]
             for b in datos["por_beneficiario"]]
    filas.append(["TOTAL", "", "", "", str(entregados), "100%"])
    y = _tabla_pdf(doc, y, ["Beneficiario", "Cédula/RIF", "CONPPA",
                            "Estado geográfico", "Entregas", "%"],
                   filas, [140, 76, 116, 76, 66, 58],
                   alineaciones=["L", "L", "L", "L", "R", "R"],
                   negrita_ultima=True)

    # 3. estados con desglose H/M (req. 7)
    geo = datos["por_geo_hm"]
    y = _titulo(doc, y,
                "Entregas por Estado geográfico — desglose de hombres y mujeres",
                reserva=140)
    y = _barras_pdf(doc, y, [str(g["valor"]) for g in geo],
                    [("Hombres", [g["hombres"] for g in geo], AZUL),
                     ("Mujeres", [g["mujeres"] for g in geo], AZUL_MUY_CLARO)],
                    USABLE, 140, entregados)
    y = _tabla_pdf(doc, y, _ENC_HM, _filas_hm(geo, entregados), _ANCHOS_HM,
                   alineaciones=_ALIN_HM, negrita_ultima=True)

    # 4. CONPPA: tabla exacta + torta (top 6 + Otros)
    conppas = datos["por_conppa"]
    y = _titulo(doc, y, "Entregas por CONPPA", reserva=11)
    filas = [[c["valor"], c["estado_geo"], c["municipio"], str(c["n"]),
              _pct(c["n"], entregados)] for c in conppas]
    filas.append(["TOTAL", "", "", str(entregados), "100%"])
    y = _tabla_pdf(doc, y, ["CONPPA", "Estado", "Municipio", "Entregas", "%"],
                   filas, [170, 96, 110, 82, 74],
                   alineaciones=["L", "L", "L", "R", "R"], negrita_ultima=True)
    y += 6
    grupos_torta = conppas[:6]
    resto = sum(c["n"] for c in conppas[6:])
    if resto:
        grupos_torta = grupos_torta + [{"valor": "Otros", "n": resto}]
    y = _avanzar(doc, y, 132)
    _torta_pdf(doc, y, [str(c["valor"]) for c in grupos_torta],
               [c["n"] for c in grupos_torta], USABLE, 132)
    return doc
