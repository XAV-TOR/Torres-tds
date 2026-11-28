"""Bandeja de entrada de sentencias: el abogado suelta el PDF oficial y el sistema hace el resto.

Carpeta (fuera de Git; en Docker se monta en /jurisprudencia):

    jurisprudencia/
      bandeja/                  ← aquí se sueltan los PDF bajados del SATJE, la CNJ o la Corte Constitucional
      bandeja/revisar/          ← lo que el lector no pudo procesar, con un .txt que explica por qué
      sentencias/<año>/<proceso>.pdf  y  <proceso>.txt   ← archivo oficial ya procesado y su texto

Por cada PDF: calcula su huella SHA-256, saca el texto, reconoce el número de proceso (del nombre del archivo o del
texto), propone los datos de la ficha y lo anota en la lista «Por conseguir» como DESCARGADA. La ficha (regla,
resumen y causales) la redacta la firma; el resultado propuesto es una lectura automática que el abogado confirma.

Las ediciones completas del Registro Oficial (EJ_*.pdf) traen muchas sentencias: van por registro_oficial.py.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
from datetime import date
from pathlib import Path

from ..procesos.cronologia import bitacora
from . import registro_oficial as ro
from .pendientes import normalizar_proceso

RAIZ = Path(os.environ.get("TORRES_TDS_JURISPRUDENCIA", "/jurisprudencia"))

PROCESO = re.compile(r"\b(\d{5})-?\s?(\d{4})-?\s?(\d{5})\b")
PROCESO_NOMBRE = re.compile(r"^(\d{5})-?(\d{4})-?(\d{5})")
MESES = {m: i for i, m in enumerate(("enero febrero marzo abril mayo junio julio agosto septiembre octubre "
                                      "noviembre diciembre").split(), 1)}
MESES["setiembre"] = 9
FECHA = re.compile(r"\b(?:lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo),?\s+(\d{1,2})\s+de\s+"
                   r"([a-záéíóú]+)\s+del?\s+(\d{4})", re.I)
SEDE = {"01": "Cuenca", "09": "Guayaquil", "17": "Quito", "13": "Portoviejo"}
RESULTADOS = [  # del contribuyente, leído de la parte resolutiva (la última coincidencia manda)
    (re.compile(r"acept\w*\s+parcialmente\s+la\s+demanda|con\s+lugar\s+parcialmente", re.I), "PARCIAL"),
    (re.compile(r"(?:acept\w*|declar\w*\s+con\s+lugar)\s+la\s+demanda", re.I), "FAVORABLE"),
    (re.compile(r"(?:rechaz\w*|desech\w*|declar\w*\s+sin\s+lugar)\s+la\s+demanda", re.I), "DESFAVORABLE"),
]


def huella(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def proponer(texto: str, nombre_archivo: str = "") -> dict:
    """Lee una sentencia y propone los datos de su ficha. Todo lo que no encuentra queda en None."""
    plano = " ".join(texto.split())
    m = PROCESO_NOMBRE.match(Path(nombre_archivo).stem) or PROCESO.search(plano[:5000])
    proceso = f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else None
    cabeza = plano[:5000].upper()

    if "CORTE CONSTITUCIONAL" in cabeza[:1500]:
        instancia, organo = "CORTE_CONSTITUCIONAL", "Pleno de la Corte Constitucional"
    elif "CORTE NACIONAL" in cabeza or (proceso and proceso[2:5] == "751"):
        instancia, organo = "CORTE_NACIONAL", "Sala Especializada de lo Contencioso Tributario"
    elif "TRIBUNAL DISTRITAL" in cabeza or "CONTENCIOSO TRIBUTARIO" in cabeza or (proceso and proceso[2:5] in ("501", "502")):
        instancia, organo = "TRIBUNAL_DISTRITAL", "Tribunal Distrital de lo Contencioso Tributario"
    else:
        instancia, organo = None, None
    ciudad = SEDE.get(proceso[:2]) if proceso and instancia == "TRIBUNAL_DISTRITAL" else (
        "Quito" if instancia in ("CORTE_NACIONAL", "CORTE_CONSTITUCIONAL") else None)

    fecha = None
    for f in FECHA.finditer(plano[:8000]):
        mes = MESES.get(f.group(2).lower())
        if mes:
            try:
                fecha = date(int(f.group(3)), mes, int(f.group(1))).isoformat()
            except ValueError:
                continue
            break

    administracion = ("SENAE" if re.search(r"ADUANA|SENAE", plano[:20000], re.I) else
                      "SRI" if re.search(r"SERVICIO DE RENTAS INTERNAS|\bSRI\b", plano[:20000]) else
                      "GAD" if re.search(r"MUNICIPAL|GOBIERNO AUT[OÓ]NOMO", plano[:20000], re.I) else None)
    actor = re.search(r"ACTOR(?:A|ES)?(?:\(ES\))?(?:/OFENDIDO\(S\))?\s*:\s*(.{3,120}?)(?:\s{2}|DEMANDAD|$)", plano, re.I)

    final = plano[-8000:]
    resultado, pos = None, -1
    for patron, valor in RESULTADOS:
        for x in patron.finditer(final):
            if x.start() > pos:
                resultado, pos = valor, x.start()
    casacion = ro.DECISION.findall(final)

    return {
        "proceso": proceso, "instancia": instancia, "organo": organo, "ciudad": ciudad, "fecha": fecha,
        "administracion": administracion, "actor": actor.group(1).strip(" ,.") if actor else None,
        "resultado_propuesto": resultado, "decision": casacion[-1].lower() if casacion else None,
        "extracto": plano[:1500], "resolutiva": final[-1500:],
    }


def _a_revisar(pdf: Path, motivo: str) -> dict:
    carpeta = pdf.parent / "revisar"
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / pdf.name
    shutil.move(pdf, destino)
    destino.with_suffix(".motivo.txt").write_text(motivo + "\n", encoding="utf-8")
    return {"archivo": pdf.name, "estado": "REVISAR", "motivo": motivo}


def procesar(conn, usuario: str, raiz: Path = RAIZ) -> list[dict]:
    """Procesa todo lo que haya en la bandeja y devuelve qué pasó con cada archivo."""
    bandeja = raiz / "bandeja"
    bandeja.mkdir(parents=True, exist_ok=True)
    salida = []
    for pdf in sorted(p for p in bandeja.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"):
        if pdf.name.upper().startswith("EJ_"):
            salida.append(_a_revisar(pdf, "Es una edición completa del Registro Oficial: se procesa con registro_oficial.py"))
            continue
        h = huella(pdf)
        ya = conn.execute("select proceso from sentencia_pendiente where huella = %s union "
                          "select proceso from precedente where huella = %s limit 1", (h, h)).fetchone()
        if ya:
            salida.append(_a_revisar(pdf, f"Este mismo archivo ya está guardado como {ya[0]}"))
            continue
        texto = ro.texto(pdf)
        if len(texto.strip()) < 200:
            salida.append(_a_revisar(pdf, "El PDF no tiene texto (es una imagen): hay que pasarlo por el OCR"))
            continue
        datos = proponer(texto, pdf.name)
        if not datos["proceso"]:
            salida.append(_a_revisar(pdf, "No se encontró el número de proceso: renombra el archivo con él "
                                          "(por ejemplo 01501-2023-00088.pdf)"))
            continue
        proceso = normalizar_proceso(datos["proceso"])
        destino = raiz / "sentencias" / proceso[6:10] / f"{proceso}.pdf"
        destino.parent.mkdir(parents=True, exist_ok=True)
        if destino.exists():
            salida.append(_a_revisar(pdf, f"Ya hay otro archivo para {proceso} con distinto contenido: compáralos"))
            continue
        shutil.move(pdf, destino)
        destino.with_suffix(".txt").write_text(texto, encoding="utf-8")
        relativo = str(destino.relative_to(raiz))
        with conn.transaction():
            fila = conn.execute(
                """insert into sentencia_pendiente (proceso, fuente_hallazgo, estado, archivo, huella, propuesta, anotado_por)
                   values (%s, 'BANDEJA', 'DESCARGADA', %s, %s, %s, %s)
                   on conflict (proceso) do update set archivo = excluded.archivo, huella = excluded.huella,
                       propuesta = excluded.propuesta,
                       estado = case when sentencia_pendiente.estado = 'PENDIENTE' then 'DESCARGADA'
                                     else sentencia_pendiente.estado end
                   returning id, (xmax = 0)""",
                (proceso, relativo, h, _json(datos), usuario)).fetchone()
            bitacora(conn, "sentencia_pendiente", fila[0], "archivo", None, f"{relativo} sha256:{h[:12]}", usuario)
        salida.append({"archivo": pdf.name, "estado": "GUARDADA", "proceso": proceso, "anotada_antes": not fila[1],
                       "resultado_propuesto": datos["resultado_propuesto"]})
    return salida


def _json(d: dict):
    from psycopg.types.json import Jsonb
    return Jsonb(d)


if __name__ == "__main__":
    import argparse
    import psycopg
    ap = argparse.ArgumentParser(description="Procesa la bandeja de sentencias")
    ap.add_argument("--raiz", type=Path, default=RAIZ)
    a = ap.parse_args()
    with psycopg.connect(os.environ["TORRES_TDS_DB"], autocommit=True) as c:
        for r in procesar(c, "bandeja (línea de comandos)", a.raiz):
            print(r)
