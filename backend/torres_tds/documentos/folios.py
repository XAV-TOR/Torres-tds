"""Control de folios de un documento escaneado: qué páginas del acto trae el PDF, cuáles faltan y cuáles se repiten.

Las actas del SRI numeran cada hoja como «Página X de N». Al escanear se pierden hojas, se repiten lotes y el OCR
lee mal algunos números (líneas de inutilización, sellos). Este módulo separa dos pasos:

1. `leer_numeros(pdf)`: lee, página por página, el número que imprime el pie (capa de texto u OCR).
2. `controlar(lecturas, textos, total)`: función pura que, con lecturas imperfectas, deduce qué página del acto es
   cada página del PDF, y devuelve faltantes, duplicadas e ilegibles.

Regla del proyecto: el resultado es un control, no una verdad; lo que no se pudo leer queda marcado para revisión.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

PATRON_PAGINA = re.compile(r"[Pp][aá]g\w*\W{0,3}(\d{1,4})\s*d[eo]\W{0,2}(\d{1,4})")
VENTANA = 3            # páginas a cada lado que se miran para corregir una lectura dudosa
SIMILITUD_DUPLICADO = 0.97
LARGO_MINIMO_DUPLICADO = 200


@dataclass
class Lectura:
    pagina_pdf: int                 # 1, 2, 3... en el orden del archivo
    numero: int | None              # «Página X de N» leído (puede venir mal)
    total: int | None               # N leído


@dataclass
class ResultadoFolios:
    total_declarado: int | None
    paginas_pdf: int
    asignacion: dict[int, int]                      # página del PDF -> página del acto
    faltantes: list[tuple[int, int]]                # rangos de páginas del acto que no están
    duplicadas: list[tuple[int, int]]               # (página PDF repetida, página PDF original)
    corregidas: list[int] = field(default_factory=list)   # páginas PDF cuyo número se dedujo (no se leyó bien)
    dudosas: dict[int, tuple[int, int]] = field(default_factory=dict)  # página PDF -> rango posible: verificar a mano
    adicionales: list[int] = field(default_factory=list)  # páginas PDF después de la última, sin folio (anexos)

    @property
    def paginas_unicas(self) -> int:
        return len(self.asignacion)

    @property
    def total_faltantes(self) -> int:
        return sum(b - a + 1 for a, b in self.faltantes)

    def resumen(self) -> str:
        partes = [f"{self.paginas_pdf} páginas en el PDF, {self.paginas_unicas} únicas"]
        if self.total_declarado:
            partes.append(f"el acto declara {self.total_declarado}")
        if self.faltantes:
            partes.append("faltan " + ", ".join(_rango(a, b) for a, b in self.faltantes)
                          + f" ({self.total_faltantes} págs.)")
        if self.duplicadas:
            partes.append(f"{len(self.duplicadas)} páginas duplicadas")
        if self.dudosas:
            partes.append(f"{len(self.dudosas)} páginas por verificar a mano")
        if self.adicionales:
            partes.append(f"{len(self.adicionales)} hojas adicionales al final sin folio "
                          f"(PDF {_rango(self.adicionales[0], self.adicionales[-1])}: anexos o razón de notificación)")
        return "; ".join(partes)


def huella(ruta: str | Path) -> str:
    """SHA-256 del archivo: prueba de que el documento no cambió desde que se cargó."""
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_pie(texto: str) -> tuple[int | None, int | None]:
    """Busca «Página X de N» en un texto; devuelve (X, N) o (None, None)."""
    m = PATRON_PAGINA.search(texto or "")
    if not m:
        return None, None
    return int(m.group(1)), int(m.group(2))


def controlar(lecturas: list[Lectura], textos: list[str] | None = None,
              total: int | None = None) -> ResultadoFolios:
    """Deduce la página del acto de cada página del PDF y arma el control de folios.

    `textos` (opcional, mismo orden que `lecturas`) permite detectar lotes escaneados dos veces.
    `total` es el N de «Página X de N»; si no se da, se toma el más leído.
    """
    if total is None:
        totales = Counter(l.total for l in lecturas if l.total)
        total = totales.most_common(1)[0][0] if totales else None

    duplicadas = _duplicadas(textos) if textos else {}
    unicas = [l for l in lecturas if l.pagina_pdf not in duplicadas]

    def valida(l: Lectura) -> bool:
        return l.numero is not None and l.numero >= 1 and (total is None or l.numero <= total)

    # desplazamiento = número leído - posición entre las páginas únicas; solo crece cuando faltan hojas
    desplaz = [(l.numero - i) if valida(l) else None for i, l in enumerate(unicas, start=1)]
    asignacion, corregidas = {}, []
    previo = 0
    for i, l in enumerate(unicas):
        vecinos = [d for d in desplaz[max(0, i - VENTANA): i + VENTANA + 1] if d is not None]
        propio = desplaz[i]
        if propio is not None and vecinos.count(propio) >= 2:
            d = propio
        elif vecinos:
            d = sorted(vecinos)[len(vecinos) // 2]
        else:
            d = previo
        d = max(d, previo)
        previo = d
        numero = i + 1 + d
        asignacion[l.pagina_pdf] = numero
        if l.numero != numero:
            corregidas.append(l.pagina_pdf)

    # Al final del acto pueden venir hojas sin «Página X de N» (anexos, razón de notificación, hojas en blanco):
    # no son páginas del acto y no se numeran más allá del total declarado.
    adicionales = []
    if total:
        for l in reversed(unicas):
            if asignacion[l.pagina_pdf] > total and not valida(l):
                adicionales.append(l.pagina_pdf)
                del asignacion[l.pagina_pdf]
                if l.pagina_pdf in corregidas:
                    corregidas.remove(l.pagina_pdf)
            else:
                break
        adicionales.reverse()
        unicas = [l for l in unicas if l.pagina_pdf in asignacion]

    dudosas = _resolver_bordes(unicas, asignacion, total)
    presentes = set(asignacion.values())
    tope = total or (max(presentes) if presentes else 0)
    faltantes = _rangos(sorted(set(range(1, tope + 1)) - presentes))
    return ResultadoFolios(total_declarado=total, paginas_pdf=len(lecturas), asignacion=asignacion,
                           faltantes=faltantes, duplicadas=sorted(duplicadas.items()), corregidas=corregidas,
                           dudosas=dudosas, adicionales=adicionales)


def _resolver_bordes(unicas: list[Lectura], asignacion: dict[int, int], total: int | None) -> dict[int, tuple[int, int]]:
    """Revisa las páginas mal leídas que caen junto a un hueco: su número no se puede deducir por la secuencia.

    Entre dos páginas confirmadas (lectura = asignación) con números p y s, k páginas mal leídas pueden ser
    cualquier número entre p+1 y s-1 si faltan hojas allí. Si la lectura conserva parte de los dígitos («19» por
    179), se elige el único candidato que los contiene en orden; si no, la página queda como dudosa con su rango.
    """
    confirmada = [l.numero == asignacion[l.pagina_pdf] for l in unicas]
    dudosas: dict[int, tuple[int, int]] = {}
    i = 0
    while i < len(unicas):
        if confirmada[i]:
            i += 1
            continue
        j = i
        while j < len(unicas) and not confirmada[j]:
            j += 1
        bloque = unicas[i:j]
        anterior = asignacion[unicas[i - 1].pagina_pdf] if i > 0 else 0
        siguiente = asignacion[unicas[j].pagina_pdf] if j < len(unicas) else (total or 0) + 1
        holgura = (siguiente - anterior - 1) - len(bloque)
        if holgura > 0:
            libre = anterior
            for k, l in enumerate(bloque):
                desde = libre + 1
                hasta = siguiente - (len(bloque) - k)
                candidatos = [n for n in range(desde, hasta + 1) if _contiene_digitos(n, l.numero)]
                if len(candidatos) == 1:
                    asignacion[l.pagina_pdf] = candidatos[0]
                else:
                    asignacion[l.pagina_pdf] = desde
                    dudosas[l.pagina_pdf] = (desde, hasta)
                libre = asignacion[l.pagina_pdf]
        i = j
    return dudosas


def _contiene_digitos(candidato: int, leido: int | None) -> bool:
    """True si los dígitos leídos aparecen en orden dentro del candidato («19» en 179, «71» en 171)."""
    if leido is None:
        return False
    resto = iter(str(candidato))
    return all(d in resto for d in str(leido))


def _duplicadas(textos: list[str]) -> dict[int, int]:
    """Páginas cuyo texto repite el de una página anterior (lote escaneado dos veces): {repetida: original}."""
    normal = [re.sub(r"\s+", " ", t or "").strip() for t in textos]
    vistos: dict[str, int] = {}
    repetidas: dict[int, int] = {}
    for i, t in enumerate(normal, start=1):
        if len(t) < LARGO_MINIMO_DUPLICADO:
            continue
        clave = t[:400]
        if clave in vistos:
            repetidas[i] = vistos[clave]
            continue
        for j in range(1, i):
            if j in repetidas or len(normal[j - 1]) < LARGO_MINIMO_DUPLICADO:
                continue
            if difflib.SequenceMatcher(None, normal[j - 1], t, autojunk=False).quick_ratio() >= SIMILITUD_DUPLICADO \
                    and difflib.SequenceMatcher(None, normal[j - 1], t).ratio() >= SIMILITUD_DUPLICADO:
                repetidas[i] = j
                break
        else:
            vistos[clave] = i
    return repetidas


def _rangos(numeros: list[int]) -> list[tuple[int, int]]:
    rangos: list[tuple[int, int]] = []
    for n in numeros:
        if rangos and n == rangos[-1][1] + 1:
            rangos[-1] = (rangos[-1][0], n)
        else:
            rangos.append((n, n))
    return rangos


def _rango(a: int, b: int) -> str:
    return str(a) if a == b else f"{a}–{b}"


# --- Lectura del PDF (requiere poppler y tesseract con el idioma «spa»; en Docker vienen instalados) ---------------

def leer_numeros(pdf: str | Path, ocr: bool = True, dpi: int = 300) -> tuple[list[Lectura], list[str]]:
    """Lee el pie de cada página. Usa la capa de texto si existe; si no, hace OCR de la franja inferior.

    Devuelve las lecturas y el texto de cada página (para detectar duplicados y para buscar después).
    """
    import pdfplumber

    lecturas: list[Lectura] = []
    textos: list[str] = []
    with pdfplumber.open(str(pdf)) as doc:
        for i, pagina in enumerate(doc.pages, start=1):
            texto = pagina.extract_text() or ""
            numero, total = leer_pie(texto)
            if numero is None and ocr:
                texto_ocr, numero, total = _ocr_pagina(pdf, i, dpi)
                texto = texto or texto_ocr
            lecturas.append(Lectura(i, numero, total))
            textos.append(texto)
    return lecturas, textos


def _ocr_pagina(pdf: str | Path, pagina: int, dpi: int) -> tuple[str, int | None, int | None]:
    import pytesseract
    from pdf2image import convert_from_path
    from PIL import ImageFilter

    imagen = convert_from_path(str(pdf), dpi=dpi, first_page=pagina, last_page=pagina, grayscale=True)[0]
    texto = pytesseract.image_to_string(imagen, lang="spa", config="--psm 6")
    numero, total = leer_pie(texto)
    if numero is None:
        # el pie suele estar cruzado por líneas de inutilización: se lee la franja inferior sin las líneas finas
        ancho, alto = imagen.size
        franja = imagen.crop((int(ancho * 0.3), int(alto * 0.8), ancho, alto))
        for filtro in (lambda b: b, lambda b: b.filter(ImageFilter.MaxFilter(3))):
            numero, total = leer_pie(pytesseract.image_to_string(filtro(franja), lang="spa", config="--psm 11"))
            if numero is not None:
                break
    return texto, numero, total
