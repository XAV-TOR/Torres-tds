"""Lectura de documentos del SRI: reconoce qué acto es y propone sus datos para llenar el formulario solo.

Corre en la máquina de la firma (pdftotext, y OCR con tesseract si el PDF es una imagen): nada sale de la firma.
Nada se guarda aquí: el lector PROPONE y el abogado confirma o corrige (regla 4). Cada dato trae el pedazo de texto
de donde salió, para verificarlo contra el documento.

Funciona con los formatos de la Dirección Zonal (DZ6-…-M): orden de determinación, requerimiento de información,
oficios (ampliación de plazo, atención de escritos), acta borrador, actas de recepción, diligencias y resoluciones.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

MESES = {m: i for i, m in enumerate(("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre "
                                     "diciembre").split(), 1)} | {"setiembre": 9}
NUMEROS = {"uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
           "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "treinta": 30}
NUMERO_ACTO = re.compile(r"\b([A-Z]{2,4}\d{0,2}-[A-Z]{6,9}\d{2}-\d{8}-[A-Z])\b")
FECHA = r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+(?:de|del)\s+(\d{4})"
ETIQUETAS = r"(?:Sujeto [Pp]asivo|Raz[oó]n [Ss]ocial|RUC|Tr[aá]mite|Representante|Se[nñ]or|Tel[eé]fono|Correo|Actividad|De mi consideraci[oó]n)"

# Código del número del acto → tipo (etapa del sistema). El asunto decide cuando el código no basta.
POR_CODIGO = {"DET": "ORDEN", "RIC": "REQUERIMIENTO", "LAC": "BORRADOR", "IOC": "OFICIO", "NAC": "ACTA_RECEPCION",
              "ICC": "DILIGENCIA", "REX": "RESOLUCION_PAGO"}
POR_ASUNTO = [(r"orden de determinaci", "ORDEN"), (r"requerimiento de informaci", "REQUERIMIENTO"),
              (r"acta borrador|\bborrador\b", "BORRADOR"), (r"acta de determinaci", "ACTA_FINAL"),
              (r"acta de recepci", "ACTA_RECEPCION"), (r"diligencia|inspecci|comparecencia", "DILIGENCIA"),
              (r"extinci|remisi|facilidades de pago", "RESOLUCION_PAGO"), (r"reclamo", "RESOLUCION"),
              (r"ampliaci[oó]n de plazo|se atiende|se informa", "OFICIO")]


@dataclass
class Dato:
    valor: object
    fuente: str                      # pedazo del texto de donde salió, para verificarlo


@dataclass
class Lectura:
    tipo: str | None
    datos: dict[str, Dato] = field(default_factory=dict)
    paginas: int = 0
    con_ocr: bool = False
    avisos: list[str] = field(default_factory=list)

    def plano(self) -> dict:
        return {"tipo": self.tipo, "paginas": self.paginas, "con_ocr": self.con_ocr, "avisos": self.avisos,
                "datos": {k: {"valor": v.valor.isoformat() if isinstance(v.valor, date) else v.valor, "fuente": v.fuente}
                          for k, v in self.datos.items()}}


def texto_de(pdf: Path) -> tuple[str, int, bool]:
    """Texto del PDF; si casi no tiene (es un escaneo), OCR en español página por página."""
    t = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    paginas = t.count("\f") or 1
    if len(t.strip()) > 300:
        return t, paginas, False
    import pytesseract
    from pdf2image import convert_from_path
    imagenes = convert_from_path(str(pdf), dpi=250, grayscale=True)
    return "\f".join(pytesseract.image_to_string(i, lang="spa") for i in imagenes), len(imagenes), True


def _fecha(m: re.Match) -> date | None:
    mes = MESES.get(m.group(2).lower())
    try:
        return date(int(m.group(3)), mes, int(m.group(1))) if mes else None
    except ValueError:
        return None


def _corto(s: str, n: int = 160) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + "…"


def leer(texto: str) -> Lectura:
    plano = " ".join(texto.split())
    datos: dict[str, Dato] = {}

    def poner(clave: str, valor, m: re.Match | str):
        if valor not in (None, "") and clave not in datos:
            datos[clave] = Dato(valor, _corto(m.group(0) if isinstance(m, re.Match) else m))

    # Número del acto: el que aparece en el título («Nro. …») o el primero del documento
    m = re.search(r"Nro\.?:?\s*" + NUMERO_ACTO.pattern, plano) or NUMERO_ACTO.search(plano)
    if m:
        poner("numero", m.group(1), m)
    m = re.search(r"Asunto:\s*(.+?)\s+" + ETIQUETAS, plano)
    asunto = m.group(1).strip(" .:") if m else ""
    if re.fullmatch(r"(?:Tr[aá]mite:?\s*)?\d{13,16}", asunto):
        # el PDF partió el asunto en dos líneas: el texto quedó antes de «Asunto:» y el trámite después
        poner("tramite", re.search(r"\d{13,16}", asunto).group(0), m)
        previo = re.search(NUMERO_ACTO.pattern + r"\s+(.{5,140}?)\s+Asunto:", plano)
        asunto = previo.group(2).strip(" –-") if previo and not previo.group(2).startswith(("Asunto", "Tr")) else ""
    if asunto:
        poner("asunto", asunto, m)
    m = re.search(r"(?:Sujeto [Pp]asivo|Raz[oó]n [Ss]ocial):\s*(.+?)\s+(?:RUC|Representante|Actividad|Tel[eé]fono)", plano)
    if m:
        poner("razon_social", m.group(1).strip(), m)
    m = re.search(r"RUC:?\s*(\d{13})", plano)
    if m:
        poner("ruc", m.group(1), m)
    m = re.search(r"DIRECCI[OÓ]N (ZONAL \d+|NACIONAL|PROVINCIAL [A-ZÁÉÍÓÚ ]+?)\b(?:\s+DEL? SERVICIO| DEPARTAMENTO|\s)", plano)
    if m:
        poner("administracion", "SRI Dirección " + m.group(1).title(), m)
    m = re.search(r"tr[aá]mite:?\s*(?:Nro\.?|No\.?)?\s*(\d{13,16})", plano, re.I)
    if m:
        poner("tramite", m.group(1), m)

    # Impuesto y ejercicio
    m = re.search(r"(IMPUESTO A LA RENTA|IMPUESTO AL VALOR AGREGADO|IMPUESTO A LA SALIDA DE DIVISAS|"
                  r"IMPUESTO A LOS CONSUMOS ESPECIALES)\s+DEL\s+EJERCICIO\s+FISCAL\s+(\d{4})", plano, re.I)
    if m:
        poner("impuesto", m.group(1).title().replace(" A La ", " a la ").replace(" Al ", " al ").replace(" A Los ", " a los ")
              .replace(" De ", " de "), m)
        poner("ejercicio", int(m.group(2)), m)
    else:
        m = re.search(r"ejercicio fiscal\s+(\d{4})", plano, re.I)
        if m:
            poner("ejercicio", int(m.group(1)), m)

    # Fechas: emisión (lugar y fecha de emisión, o el NOTIFÍQUESE del cierre)
    m = (re.search(r"[Ll]ugar y fecha de emisi[oó]n:\s*([A-ZÁÉÍÓÚa-záéíóú ]+),\s*" + FECHA, plano)
         or re.search(r"NOTIF[IÍ]QUESE\.?-?\s*([A-ZÁÉÍÓÚa-záéíóú ]+?)\s*a?,\s*" + FECHA, plano))
    if m:
        f = _fecha(re.match(FECHA, f"{m.group(2)} de {m.group(3)} de {m.group(4)}", re.I))
        poner("fecha_emision", f, m)
        poner("ciudad", m.group(1).strip().title(), m)

    # Personas
    m = re.search(r"funcionari[oa] responsable a\s+(.+?)\s+y como auditor[ao]? altern[oa] a\s+(.+?)(?:,|\s+para)", plano)
    if m:
        poner("auditor_responsable", m.group(1).strip(), m)
        poner("auditor_alterno", m.group(2).strip(), m)
    m = re.search(r"Contador actual:\s*([A-ZÁÉÍÓÚÑ ]+?)\s+RUC", plano)
    if m:
        poner("contador_actual", m.group(1).strip().title(), m)
    m = re.search(r"Contador[a]? en el ejercicio fiscal en\s+([A-ZÁÉÍÓÚÑ ]+?)\s+determinaci[oó]n", plano) or \
        re.search(r"Contador[a]? (?:del|en el) ejercicio[^:]*:\s*([A-ZÁÉÍÓÚÑ ]+?)\s+RUC", plano)
    if m:
        poner("contador_ejercicio", m.group(1).strip().title(), m)
    m = (re.search(r"Representante legal actual y del ejercicio\s+([A-ZÁÉÍÓÚÑ ]{8,}?)\s+fiscal", plano)
         or re.search(r"(?:Representante [Ll]egal[^:]*|Se[nñ]or):\s*([A-ZÁÉÍÓÚÑ ]{8,}?)(?:\d|\s+(?:Representante|Direcci|RUC|N[uú]mero|Nro|fiscal|Domicilio|Medios|El art))", plano))
    if m:
        poner("representante", m.group(1).strip().title(), m)
    m = re.search(r"NOTIF[IÍ]QUESE.{0,60}?\d{4}\s+([A-ZÁÉÍÓÚÑ ]{8,}?)\s+(?:JEFE|DIRECTOR|DIRECTORA|ANALISTA|SUPERVISOR|COORDINADOR|SECRETARI)", plano)
    if m:
        poner("firmado_por", m.group(1).strip().title(), m)

    # Plazo que otorga el acto (el que se concede, no los que cita de actos anteriores). Se busca después de saber
    # el tipo: una resolución o un acta citan plazos de otros actos que no corren desde su notificación.
    m = (re.search(r"(?:deber[aá] ser presentada|presente|presentar)[^.]{0,120}?plazo de\s+(\d+)\s*\(([a-z]+)\)\s*d[ií]as h[aá]biles", plano, re.I)
         or re.search(r"(\d+)\s*\(([a-z]+)\)\s*d[ií]as h[aá]biles adicionales", plano, re.I))
    if m:
        poner("plazo_dias", int(m.group(1)), m)
        if "adicionales" in m.group(0):
            poner("es_ampliacion", True, m)
    else:
        m = re.search(r"plazo de\s+(" + "|".join(NUMEROS) + r")\s+d[ií]as h[aá]biles", plano, re.I)
        if m:
            poner("plazo_dias", NUMEROS[m.group(1).lower()], m)

    # Tipo del acto
    tipo = None
    if "numero" in datos:
        codigo = re.search(r"-[A-Z]{2}([A-Z]{3})[A-Z]?\d{2}-", datos["numero"].valor)
        tipo = POR_CODIGO.get(codigo.group(1)) if codigo else None
        if not tipo:
            tipo = next((t for k, t in POR_CODIGO.items() if k in datos["numero"].valor.split("-")[1]), None)
    titulo = plano[:600].lower() + " " + str(datos.get("asunto", Dato("", "")).valor).lower()
    for patron, t in POR_ASUNTO:
        if re.search(patron, titulo):
            tipo = tipo or t
            break

    if tipo not in ("REQUERIMIENTO", "OFICIO", "DILIGENCIA", "BORRADOR"):
        datos.pop("plazo_dias", None)
        datos.pop("es_ampliacion", None)
    elif tipo == "OFICIO" and re.search(r"ampliaci[oó]n de plazo", str(datos.get("asunto", Dato("", "")).valor), re.I) \
            and "plazo_dias" in datos:
        datos.setdefault("es_ampliacion", Dato(True, datos["asunto"].fuente))
    lectura = Lectura(tipo, datos)
    if not tipo:
        lectura.avisos.append("No se reconoció el tipo de documento: elígelo a mano")
    for clave in ("numero", "fecha_emision"):
        if clave not in datos:
            lectura.avisos.append(f"No se encontró {clave.replace('_', ' ')}: revisa el documento")
    lectura.avisos.append("La fecha de notificación no viene en el documento: es la del buzón del SRI o la de la casilla")
    return lectura


def leer_pdf(pdf: Path) -> dict:
    texto, paginas, ocr = texto_de(pdf)
    lectura = leer(texto)
    lectura.paginas, lectura.con_ocr = paginas, ocr
    if ocr:
        lectura.avisos.insert(0, "El PDF era una imagen: se leyó con OCR; verifica cada dato contra el documento")
    return lectura.plano()
