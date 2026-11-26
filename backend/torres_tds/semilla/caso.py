"""Carga el caso semilla (determinación de Impuesto a la Renta 2022, anonimizada) desde seed/caso_semilla_glosas.csv.

    python -m torres_tds.semilla.caso          # crea el expediente si no existe

Sirve como dato de prueba y como línea base de las métricas: USD 779.380,98 de glosas a conciliación en el
acta borrador.
"""

from __future__ import annotations

import csv
import os
from decimal import Decimal
from pathlib import Path

import psycopg

SEMILLA = Path(os.environ.get("TORRES_TDS_SEMILLA", Path(__file__).resolve().parents[3] / "seed" / "caso_semilla_glosas.csv"))
RUC_SEMILLA = "0999999999001"

AFECTA = {
    "Conciliación tributaria": "CONCILIACION",
    "Estado de resultados": "RESULTADOS",
    "Reclasificación": "RECLASIFICACION",
    "Crédito tributario": "CREDITO",
}
POSTURA = {"Acepta": "ACEPTA", "Impugna": "IMPUGNA", "Parcial": "PARCIAL", "Por definir": "POR_DEFINIR"}


def _monto(texto: str) -> Decimal | None:
    return Decimal(texto) if texto not in ("", None) else None


def _cuadro_pagina(ref: str) -> tuple[str | None, str | None]:
    """«C.8, 8A / p.34–45» -> ('C.8, 8A', '34–45')."""
    if not ref:
        return None, None
    cuadro, _, pagina = ref.partition("/")
    cuadro = cuadro.strip().strip("—").strip() or None
    pagina = pagina.strip().removeprefix("p.").strip() or None
    if pagina is None and cuadro and cuadro.startswith("p."):
        return None, cuadro.removeprefix("p.").strip()
    return cuadro, pagina


def cargar(conn, archivo: Path = SEMILLA) -> int:
    """Crea cliente, expediente, actos y glosas del caso semilla. Devuelve el id del expediente (idempotente)."""
    fila = conn.execute("select e.id from expediente e join cliente c on c.id = e.cliente_id "
                        "where c.ruc = %s and e.ejercicio = 2022", (RUC_SEMILLA,)).fetchone()
    if fila:
        return fila[0]
    with conn.transaction():
        cliente = conn.execute(
            "insert into cliente (ruc, razon_social, tipo) values (%s, %s, %s) returning id",
            (RUC_SEMILLA, "CLIENTE SEMILLA S.A. (PRUEBAS)", "Contribuyente especial")).fetchone()[0]
        expediente = conn.execute(
            "insert into expediente (cliente_id, impuesto, ejercicio, administracion, via_procesal, estado) "
            "values (%s, 'Impuesto a la Renta', 2022, 'SRI', 'determinación', 'PAGADO') returning id",
            (cliente,)).fetchone()[0]
        actos = {}
        for etapa, numero in (("BORRADOR", "ACTA BORRADOR (SEMILLA)"), ("ACTA_FINAL", "ACTA DE DETERMINACIÓN (SEMILLA)")):
            actos[etapa] = conn.execute(
                "insert into acto (expediente_id, etapa, numero) values (%s, %s, %s) returning id",
                (expediente, etapa, numero)).fetchone()[0]
        with open(archivo, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                glosa = conn.execute(
                    "insert into glosa (expediente_id, casilla, seccion, concepto, causal, afecta) "
                    "values (%s, %s, %s, %s, %s, %s) returning id",
                    (expediente, r["casilla"], r["seccion"], r["concepto"], r["causal"], AFECTA[r["afecta"]])).fetchone()[0]
                for etapa, monto, ref in (("BORRADOR", r["valor_borrador"], r["ref_borrador"]),
                                          ("ACTA_FINAL", r["valor_acta_final"], r["ref_acta_final"])):
                    cuadro, pagina = _cuadro_pagina(ref)
                    conn.execute("insert into glosa_valor (glosa_id, acto_id, monto, cuadro, pagina) "
                                 "values (%s, %s, %s, %s, %s)", (glosa, actos[etapa], _monto(monto), cuadro, pagina))
                conn.execute("insert into decision (glosa_id, postura, decidido_por) values (%s, %s, 'caso semilla')",
                             (glosa, POSTURA[r["postura"]]))
    return expediente


if __name__ == "__main__":
    from ..api.db import dsn

    with psycopg.connect(dsn(), autocommit=True) as conn:
        print(f"expediente semilla: {cargar(conn)}")
