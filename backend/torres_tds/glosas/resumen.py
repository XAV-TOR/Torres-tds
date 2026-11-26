"""Indicadores de un expediente: lo glosado en el borrador, lo que quedó en el acta final y lo que se desvaneció.

Las glosas sin valor final (por ejemplo, porque faltan páginas del acta) se estiman con su valor del borrador y se
reportan aparte, para que el indicador nunca esconda lo que no se ha confirmado. Las glosas con valor final pero sin
borrador cargado (SIN_BORRADOR) suman al acta final y no al desvanecimiento, que solo se mide donde hay dos etapas.
"""

from __future__ import annotations

from decimal import Decimal

CERO = Decimal("0.00")


def glosas(conn, expediente_id: int) -> list[dict]:
    filas = conn.execute(
        """select g.id, g.casilla, g.seccion, g.concepto, g.causal, g.afecta,
                  e.valor_borrador, e.valor_final, e.estado,
                  (select d.postura from decision d where d.glosa_id = g.id order by d.decidido_en desc, d.id desc limit 1)
           from glosa g join glosa_estado e on e.glosa_id = g.id
           where g.expediente_id = %s order by g.id""", (expediente_id,)).fetchall()
    claves = ("id", "casilla", "seccion", "concepto", "causal", "afecta", "valor_borrador", "valor_final", "estado",
              "postura")
    return [dict(zip(claves, f)) for f in filas]


def resumen(conn, expediente_id: int) -> dict:
    lista = glosas(conn, expediente_id)
    conc = [g for g in lista if g["afecta"] == "CONCILIACION"]
    borrador = sum((g["valor_borrador"] or CERO for g in conc), CERO)
    confirmado = sum((g["valor_final"] for g in conc if g["valor_final"] is not None), CERO)
    por_confirmar = sum((g["valor_borrador"] or CERO for g in conc if g["valor_final"] is None), CERO)
    estimado = confirmado + por_confirmar
    sin_borrador = sum((g["valor_final"] for g in conc if g["valor_borrador"] is None and g["valor_final"] is not None),
                       CERO)
    desvanecido = borrador - (estimado - sin_borrador)
    impugnado = sum((g["valor_borrador"] or CERO for g in conc if g["postura"] in ("IMPUGNA", "PARCIAL")), CERO)

    por_causal: dict[str, dict] = {}
    for g in conc:
        c = por_causal.setdefault(g["causal"] or "Sin causal", {"borrador": CERO, "desvanecido": CERO, "glosas": 0})
        c["glosas"] += 1
        c["borrador"] += g["valor_borrador"] or CERO
        if g["valor_final"] is not None and g["valor_borrador"] is not None:
            c["desvanecido"] += (g["valor_borrador"] or CERO) - g["valor_final"]

    return {
        "glosas": len(lista),
        "conciliacion_borrador": borrador,
        "conciliacion_final_confirmado": confirmado,
        "conciliacion_por_confirmar": por_confirmar,
        "conciliacion_final_estimado": estimado,
        "desvanecido": desvanecido,
        "porcentaje_desvanecido": _pct(desvanecido, borrador),
        "impugnado": impugnado,
        "exito_sobre_impugnado": _pct(desvanecido, impugnado),
        "glosas_por_confirmar": sum(1 for g in lista if g["estado"] == "POR_CONFIRMAR"),
        "conciliacion_sin_borrador": sin_borrador,
        "glosas_sin_borrador": sum(1 for g in lista if g["estado"] == "SIN_BORRADOR"),
        "por_causal": por_causal,
    }


def _pct(parte: Decimal, total: Decimal) -> Decimal | None:
    return (parte * 100 / total).quantize(Decimal("0.1")) if total else None
