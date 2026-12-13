"""Reporte de una página por patrocinado: la situación de todos sus casos, para el cliente o el comité.

Junta lo que ya calcula el sistema, sin cifras nuevas: por expediente, la etapa, lo glosado en el borrador y en el
acta final, lo desvanecido y la exposición NIC 37; para la empresa, los plazos y pendientes más cercanos y los
ejercicios que el SRI todavía puede determinar. Es la misma ficha, resumida para imprimir.
"""

from __future__ import annotations

from datetime import date

from ..glosas import exposicion, resumen
from . import panel

LIMITE_ALERTAS = 6


def reporte(conn, cliente_id: int, hoy: date | None = None) -> dict | None:
    hoy = hoy or date.today()
    f = panel.ficha(conn, cliente_id, hoy)
    if f is None:
        return None
    expo = exposicion.por_cliente(conn, cliente_id, hoy)
    casos = []
    for e in f["expedientes"]:
        r = resumen.resumen(conn, e["id"])
        x = expo.get(e["id"], {})
        casos.append({
            "id": e["id"], "caso": f"{e['impuesto']} {e['ejercicio']}", "administracion": e["administracion"],
            "estado": e["estado"], "ultimo": e["ultimo"], "glosas": r["glosas"],
            "borrador": r["conciliacion_borrador"], "final": r["conciliacion_final_estimado"],
            "por_confirmar": r["conciliacion_por_confirmar"], "desvanecido": r["desvanecido"],
            "porcentaje_desvanecido": r["porcentaje_desvanecido"],
            "probable": x.get("PROBABLE"), "posible": x.get("POSIBLE"), "remota": x.get("REMOTA"),
            "sin_calificar": x.get("SIN_CALIFICAR"), "aceptado": x.get("ACEPTADO"), "en_juego": x.get("en_juego"),
        })
    total = {k: sum((c[k] or 0 for c in casos), 0) for k in
             ("borrador", "final", "desvanecido", "probable", "posible", "remota", "sin_calificar", "aceptado", "en_juego")}
    vigente = next((r["nombre"] for r in f["representantes"] if not r["hasta"]), None)
    return {
        "patrocinado": {"id": f["id"], "ruc": f["ruc"], "razon_social": f["razon_social"], "representante": vigente},
        "fecha": hoy, "casos": casos, "total": total,
        "alertas": [a for a in f["alertas"] if a["nivel"] in ("ROJO", "AMBAR")][:LIMITE_ALERTAS],
        "alertas_total": len(f["alertas"]),
        "caducidades_abiertas": [c for c in f["caducidades"] if c["estado"] == "ABIERTA"],
    }
