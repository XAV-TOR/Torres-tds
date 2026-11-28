"""Cosecha de sentencias tributarias desde el Registro Oficial (Edición Jurídica), fuente oficial y pública.

El Registro Oficial publica en su Edición Jurídica las sentencias de la Corte Nacional; la Sala Especializada de lo
Contencioso Tributario sale en algunas ediciones. Este módulo:

1. lista las ediciones de un mes (el mismo servicio que usa la página del Registro Oficial),
2. descarga cada PDF una sola vez y con pausa entre descargas (no saturar el servidor público),
3. con el texto (pdftotext), separa cada juicio y extrae sus datos básicos.

Solo usa la biblioteca estándar para poder correr en la Mac o dentro del contenedor:

    python -m torres_tds.jurisprudencia.registro_oficial listar --anio 2026 --mes 11 --carpeta jurisprudencia/ro
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

PAGINA = "https://www.registroficial.gob.ec/266381-2/"          # Edición Jurídica
AJAX = "https://www.registroficial.gob.ec/wp-admin/admin-ajax.php"
AGENTE = "TorresTDS/0.1 (consulta de jurisprudencia publica; torresblfirm.com)"
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]
PAUSA = 1.5                                                     # segundos entre descargas


@dataclass
class Edicion:
    numero: str
    fecha: str
    paginas: int | None
    url: str


def _pedir(url: str, datos: dict | None = None) -> bytes:
    cuerpo = urllib.parse.urlencode(datos).encode() if datos else None
    req = urllib.request.Request(url, data=cuerpo, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def arbol() -> dict[tuple[int, str], tuple[str, str, str]]:
    """(año, mes) -> (year_id, mes_id, id_carpeta), leído del árbol de la página de la Edición Jurídica."""
    t = _pedir(PAGINA).decode("utf-8", "ignore")
    salida, anio = {}, None
    for m in re.finditer(r'kilur-primer-li">\s*(\d{4})<ul>|data-year-id="(\d+)" data-mes-id="(\d+)" '
                         r'data-id-carpeta="(\d+)" data-name="([^"]+)"', t):
        if m.group(1):
            anio = int(m.group(1))
        elif anio:
            salida[(anio, m.group(5))] = (m.group(2), m.group(3), m.group(4))
    return salida


def listar(anio: int, mes: int) -> list[Edicion]:
    ids = arbol().get((anio, MESES[mes - 1]))
    if not ids:
        raise ValueError(f"el Registro Oficial no lista la Edición Jurídica de {MESES[mes - 1]} {anio}")
    year_id, mes_id, carpeta = ids
    ediciones, pagina = [], 1
    while True:
        r = json.loads(_pedir(AJAX, {"action": "get_term_post_kilur_con_imagen", "year_id": year_id,
                                     "mes_id": mes_id, "name_folder": MESES[mes - 1], "page": pagina,
                                     "id_carpeta": carpeta}))
        h = r.get("data") or ""
        tarjetas = re.findall(r"card__title_numero_imagen'>([^<]+)</h4>\s*<p class='txt_fecha_post_imagen'>([^<]+)"
                              r"</p>\s*<p class='txt_fecha_post_imagen'>([^<]+)</p>\s*<a href='([^']+)'", h)
        if not tarjetas:
            break
        for numero, fecha, paginas, url in tarjetas:
            n = re.search(r"\d+", paginas)
            ediciones.append(Edicion(" ".join(numero.split()), fecha.strip(), int(n.group()) if n else None,
                                     html.unescape(url)))
        ultimas = [int(p) for p in re.findall(r"data-page=\"(\d+)\"", h)]
        if not ultimas or pagina >= max(ultimas):
            break
        pagina += 1
    return ediciones


def descargar(ediciones: list[Edicion], carpeta: Path) -> list[Path]:
    carpeta.mkdir(parents=True, exist_ok=True)
    rutas = []
    for e in ediciones:
        nombre = re.sub(r"\D+", "", e.numero.split("Nº")[-1]) or hashlib.sha1(e.url.encode()).hexdigest()[:10]
        ruta = carpeta / f"EJ_{nombre}.pdf"
        if not ruta.exists() or ruta.stat().st_size == 0:
            ruta.write_bytes(_pedir(e.url))
            time.sleep(PAUSA)
        rutas.append(ruta)
    return rutas


# --- Lectura de una edición ----------------------------------------------------------------------------------------
SALA_TRIBUTARIA = re.compile(r"CONTENCIOSO\s+TRIBUTARIO", re.I)
JUICIO = re.compile(r"Juicio\s+No\.?\s*J?(\d{5})-?\s?(\d{4})-?\s?(\d{3,5})", re.I)
DECISION = re.compile(r"(no\s+casa[r]?|casa[r]?\s+(?:parcialmente\s+)?la\s+sentencia|rechaza[r]?\s+el\s+recurso|"
                      r"inadmit\w+|acepta[r]?\s+el\s+recurso|desecha[r]?\s+el\s+recurso)", re.I)


def texto(pdf: Path) -> str:
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout


def es_tributaria(t: str) -> bool:
    """La edición trae sentencias de la Sala de lo Contencioso Tributario (se mira el sumario de las primeras hojas)."""
    return bool(SALA_TRIBUTARIA.search(t[:6000]))


@dataclass
class Sentencia:
    proceso: str
    edicion: str
    pagina_pdf: int
    administracion: str | None
    decision: str | None
    ponente: str | None
    extracto: str


def separar(t: str, edicion: str) -> list[Sentencia]:
    """Corta el texto en sentencias por el encabezado «Juicio No.» y saca lo básico de cada una."""
    paginas = t.split("\f")
    inicio_pagina, pos = [], 0
    for p in paginas:
        inicio_pagina.append(pos)
        pos += len(p) + 1
    cortes = [m for m in JUICIO.finditer(t)]
    vistos, salida = set(), []
    for i, m in enumerate(cortes):
        proceso = f"{m.group(1)}-{m.group(2)}-{m.group(3).zfill(5)}"
        if proceso in vistos:
            continue
        vistos.add(proceso)
        fin = next((c.start() for c in cortes[i + 1:] if c.group(0) != m.group(0)), len(t))
        cuerpo = t[m.start():fin]
        plano = " ".join(cuerpo.split())
        adm = ("SENAE" if re.search(r"ADUANA|SENAE", plano, re.I) else
               "SRI" if re.search(r"SERVICIO DE RENTAS INTERNAS|\bSRI\b", plano) else
               "GAD" if re.search(r"MUNICIPAL|GOBIERNO AUT[OÓ]NOMO", plano, re.I) else None)
        dec = DECISION.findall(plano[-6000:])
        pon = re.search(r"JUEZ(?:A)? PONENTE:?\s*([A-ZÁÉÍÓÚÑ .]+?)(?:,|JUEZ)", plano)
        pagina = sum(1 for p in inicio_pagina if p <= m.start())
        salida.append(Sentencia(proceso, edicion, pagina, adm, dec[-1].lower() if dec else None,
                                pon.group(1).strip() if pon else None, plano[:1200]))
    return salida


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("accion", choices=["listar", "descargar", "leer"])
    ap.add_argument("--anio", type=int)
    ap.add_argument("--mes", type=int)
    ap.add_argument("--carpeta", type=Path, default=Path("jurisprudencia/ro"))
    a = ap.parse_args()
    if a.accion in ("listar", "descargar"):
        ed = listar(a.anio, a.mes)
        (a.carpeta).mkdir(parents=True, exist_ok=True)
        (a.carpeta / f"ediciones_{a.anio}_{a.mes:02d}.json").write_text(
            json.dumps([asdict(e) for e in ed], ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(ed)} ediciones en {MESES[a.mes - 1]} {a.anio}")
        if a.accion == "descargar":
            print(f"{len(descargar(ed, a.carpeta / 'pdf'))} PDF en {a.carpeta / 'pdf'}")
    else:
        resultado = []
        for pdf in sorted((a.carpeta / "pdf").glob("EJ_*.pdf")):
            t = texto(pdf)
            if es_tributaria(t):
                resultado += [asdict(s) for s in separar(t, pdf.stem)]
        (a.carpeta / "sentencias_tributarias.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=1),
                                                               encoding="utf-8")
        print(f"{len(resultado)} sentencias en ediciones con la Sala de lo Contencioso Tributario")


if __name__ == "__main__":
    main()
