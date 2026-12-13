"""Exposición por glosa (NIC 37): monto en juego y probabilidad de perderlo.

Monto en juego: el valor vigente de la glosa, el del acta final o, si aún no consta, el del borrador (estimado). No
cuentan las glosas desvanecidas (valor 0) ni las que la firma decidió ACEPTAR: esas ya no son una contingencia sino
una obligación cierta, y se reportan aparte. Es la BASE glosada; el impuesto, los intereses y el recargo son un paso
posterior que depende de la tarifa del contribuyente.

Calificación sugerida, con la jurisprudencia de la causal de la glosa (misma lógica que la analítica por causal):

1. Un precedente obligatorio vigente decide: en contra del contribuyente → PROBABLE; a favor → REMOTA.
2. Si hay suficientes causas decididas (MINIMO_CAUSAS), se mira la proporción en contra (las parciales cuentan como
   media pérdida): mayor que UMBRAL_PROBABLE → PROBABLE; hasta UMBRAL_REMOTA → REMOTA; en medio → POSIBLE.
3. Sin base suficiente → POSIBLE, y se dice que falta jurisprudencia.

La calificación que vale es la que confirma un abogado; la sugerencia solo la acompaña.
"""

from __future__ import annotations

import unicodedata
from datetime import date
from decimal import Decimal

from ..patrocinados import precedentes
from ..procesos.cronologia import bitacora
from .resumen import CERO, glosas as lista_glosas

CALIFICACIONES = ("PROBABLE", "POSIBLE", "REMOTA")


def _clave(texto: str | None) -> str:
    t = unicodedata.normalize("NFD", (texto or "").strip().lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def criterios(conn, hoy: date | None = None) -> dict[str, Decimal]:
    """Umbrales vigentes a la fecha (el registro más reciente con vigente_desde <= hoy)."""
    filas = conn.execute(
        """select distinct on (codigo) codigo, valor from criterio_exposicion
           where vigente_desde <= %s order by codigo, vigente_desde desc""", (hoy or date.today(),)).fetchall()
    return {c: v for c, v in filas}


def sugerir(estadistica: dict | None, umbrales: dict[str, Decimal]) -> tuple[str, str]:
    """(calificación, fundamento) para una causal, a partir de su fila de precedentes.por_causal."""
    if not estadistica:
        return "POSIBLE", "Sin jurisprudencia cargada para esta causal: no hay base para estimar."
    s = estadistica
    if s["obligatorios_desfavorables"] and not s["obligatorios_favorables"]:
        return "PROBABLE", "Hay un precedente obligatorio vigente en contra del contribuyente en esta causal."
    if s["obligatorios_favorables"] and not s["obligatorios_desfavorables"]:
        return "REMOTA", "Hay un precedente obligatorio vigente a favor del contribuyente en esta causal."
    total = s["total"]
    minimo = int(umbrales.get("MINIMO_CAUSAS", 3))
    detalle = (f"{s['favorables']} a favor, {s['desfavorables']} en contra y {s['parciales']} parciales "
               f"de {total} decididas")
    if total < minimo:
        return "POSIBLE", f"Base insuficiente ({detalle}; se piden al menos {minimo})."
    perdida = (Decimal(s["desfavorables"]) + Decimal(s["parciales"]) / 2) / total
    pct = f"{(perdida * 100).quantize(Decimal('1'))} % en contra"
    if perdida > umbrales.get("UMBRAL_PROBABLE", Decimal("0.5")):
        return "PROBABLE", f"{pct} ({detalle})."
    if perdida <= umbrales.get("UMBRAL_REMOTA", Decimal("0.1")):
        return "REMOTA", f"{pct} ({detalle})."
    return "POSIBLE", f"{pct} ({detalle})."


def monto_en_juego(g: dict) -> tuple[Decimal, bool]:
    """(monto, estimado): el valor del acta final, o el del borrador si el final no consta."""
    if g["valor_final"] is not None:
        return g["valor_final"], False
    return g["valor_borrador"] or CERO, True


def exposicion(conn, expediente_id: int, hoy: date | None = None) -> dict:
    umbrales = criterios(conn, hoy)
    estad = {_clave(c["causal"]): c for c in precedentes.por_causal(conn)}
    vigentes = {gid: (cal, sug, fund, por, en) for gid, cal, sug, fund, por, en in conn.execute(
        """select distinct on (k.glosa_id) k.glosa_id, k.calificacion, k.sugerida, k.fundamento, k.calificado_por,
                  k.calificado_en
           from glosa_calificacion k join glosa g on g.id = k.glosa_id
           where g.expediente_id = %s order by k.glosa_id, k.calificado_en desc, k.id desc""",
        (expediente_id,)).fetchall()}

    filas = []
    totales = {c: CERO for c in CALIFICACIONES} | {"SIN_CALIFICAR": CERO, "ACEPTADO": CERO, "ESTIMADO": CERO}
    for g in lista_glosas(conn, expediente_id):
        monto, estimado = monto_en_juego(g)
        sugerida, fundamento = sugerir(estad.get(_clave(g["causal"])), umbrales)
        actual = vigentes.get(g["id"])
        fila = {"id": g["id"], "casilla": g["casilla"], "concepto": g["concepto"], "causal": g["causal"],
                "afecta": g["afecta"], "estado": g["estado"], "postura": g["postura"], "monto_en_juego": monto,
                "estimado": estimado, "sugerida": sugerida, "fundamento_sugerido": fundamento,
                "calificacion": actual[0] if actual else None, "fundamento": actual[2] if actual else None,
                "calificado_por": actual[3] if actual else None, "calificado_en": actual[4] if actual else None}
        if g["postura"] == "ACEPTA":
            fila["situacion"] = "ACEPTADA"
            totales["ACEPTADO"] += monto
        elif monto == 0:
            fila["situacion"] = "SIN_MONTO"       # desvanecida o reclasificación: no hay nada en juego
        else:
            fila["situacion"] = "EN_JUEGO"
            totales[fila["calificacion"] or "SIN_CALIFICAR"] += monto
            if estimado:
                totales["ESTIMADO"] += monto
        filas.append(fila)
    en_juego = sum((totales[c] for c in (*CALIFICACIONES, "SIN_CALIFICAR")), CERO)
    return {"glosas": filas, "totales": totales, "en_juego": en_juego,
            "umbrales": {k: float(v) for k, v in umbrales.items()}}


def calificar(conn, glosa_id: int, calificacion: str, fundamento: str | None, usuario: str,
              hoy: date | None = None) -> int:
    """Registra la calificación confirmada por un abogado, con la sugerencia del momento y la bitácora."""
    if calificacion not in CALIFICACIONES:
        raise ValueError(f"calificación inválida: {calificacion}")
    g = conn.execute("select causal from glosa where id = %s", (glosa_id,)).fetchone()
    if not g:
        raise ValueError("glosa no encontrada")
    estad = {_clave(c["causal"]): c for c in precedentes.por_causal(conn)}
    sugerida, _ = sugerir(estad.get(_clave(g[0])), criterios(conn, hoy))
    with conn.transaction():
        anterior = conn.execute(
            "select calificacion from glosa_calificacion where glosa_id = %s order by calificado_en desc, id desc limit 1",
            (glosa_id,)).fetchone()
        nuevo = conn.execute(
            """insert into glosa_calificacion (glosa_id, calificacion, sugerida, fundamento, calificado_por)
               values (%s, %s, %s, %s, %s) returning id""",
            (glosa_id, calificacion, sugerida, fundamento, usuario)).fetchone()[0]
        bitacora(conn, "glosa", glosa_id, "calificacion_nic37", anterior[0] if anterior else None, calificacion, usuario)
    return nuevo


def por_cliente(conn, cliente_id: int, hoy: date | None = None) -> dict[int, dict]:
    """Totales de exposición de cada expediente del patrocinado (para el panel y el reporte)."""
    salida = {}
    for (eid,) in conn.execute("select id from expediente where cliente_id = %s", (cliente_id,)).fetchall():
        e = exposicion(conn, eid, hoy)
        salida[eid] = {"en_juego": e["en_juego"], **e["totales"]}
    return salida
