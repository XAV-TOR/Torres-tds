"""Control de folios con las lecturas reales del OCR de dos actas (solo los números del pie, sin contenido)."""

import random
from pathlib import Path

from torres_tds.documentos.folios import Lectura, _contiene_digitos, controlar, leer_pie

DATOS = Path(__file__).parent / "datos"


def cargar(nombre: str) -> list[Lectura]:
    lecturas = []
    for linea in (DATOS / nombre).read_text(encoding="utf-8").splitlines():
        if linea.startswith("#") or not linea.strip():
            continue
        p, n, t = linea.split("|")
        lecturas.append(Lectura(int(p), int(n) if n else None, int(t) if t else None))
    return lecturas


def textos_sinteticos(paginas: int, duplicadas: dict[int, int]) -> list[str]:
    """Texto distinto por página; las duplicadas copian el texto de su original."""
    azar = random.Random(7)
    palabras = ["glosa", "costo", "cuadro", "renta", "factura", "proveedor", "casilla", "gasto", "valor", "acta"]
    textos = [" ".join(f"{azar.choice(palabras)}{azar.randint(0, 999)}" for _ in range(80)) for _ in range(paginas)]
    for repetida, original in duplicadas.items():
        textos[repetida - 1] = textos[original - 1]
    return textos


def test_leer_pie_tolera_ruido_del_ocr():
    assert leer_pie("Acta ... Página 163 de 343 ...") == (163, 343)
    assert leer_pie("/ NS Página 1 do 343 /") == (1, 343)
    assert leer_pie("Pagina 2 de'343") == (2, 343)
    assert leer_pie("sin pie") == (None, None)


def test_digitos_perdidos():
    assert _contiene_digitos(179, 19)
    assert _contiene_digitos(171, 71)
    assert not _contiene_digitos(172, 19)


def test_acta_final_con_hojas_faltantes_y_lote_duplicado():
    lecturas = cargar("lecturas_acta_final.txt")
    assert len(lecturas) == 311
    textos = textos_sinteticos(311, {p: p - 78 for p in range(280, 312)})   # PDF 280–311 repite 202–233

    r = controlar(lecturas, textos, total=343)

    assert r.paginas_unicas == 279
    assert r.duplicadas[0] == (280, 202) and r.duplicadas[-1] == (311, 233) and len(r.duplicadas) == 32
    assert r.faltantes == [(38, 44), (89, 94), (172, 178), (222, 228), (307, 343)]
    assert r.total_faltantes == 64
    assert r.asignacion[159] == 179          # leída como «19»: se deduce por los dígitos
    assert set(r.dudosas) == {200, 201}      # ilegibles junto a un hueco: quedan para verificar a mano


def test_acta_borrador_completa():
    r = controlar(cargar("lecturas_acta_borrador.txt"))
    assert r.total_declarado == 290
    assert r.paginas_unicas == 290
    assert r.faltantes == [] and r.duplicadas == [] and r.dudosas == {}
    assert all(r.asignacion[p] == p for p in r.asignacion)


def test_hojas_sin_folio_al_final_no_son_paginas_del_acta():
    # Acta IR 2021: 507 páginas numeradas completas + 5 hojas finales sin pie (anexo de pronto pago y una en blanco).
    r = controlar(cargar("lecturas_acta_2021.txt"), total=507)
    assert r.faltantes == []
    assert r.paginas_unicas == 507
    assert r.adicionales == [508, 509, 510, 511, 512]
    assert max(r.asignacion.values()) == 507
