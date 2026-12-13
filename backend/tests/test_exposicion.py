"""Exposición NIC 37 por glosa y reporte de una página por patrocinado."""

import io
import os
from decimal import Decimal

import pytest

from torres_tds.api.migrar import migrar
from torres_tds.glosas import exposicion
from torres_tds.patrocinados import precedentes, reporte
from torres_tds.semilla.caso import cargar

pytestmark = pytest.mark.skipif(not os.environ.get("TORRES_TDS_DB_PRUEBAS"), reason="defina TORRES_TDS_DB_PRUEBAS")

UMBRALES = {"MINIMO_CAUSAS": Decimal(3), "UMBRAL_PROBABLE": Decimal("0.5"), "UMBRAL_REMOTA": Decimal("0.1")}


def fila(fav=0, desf=0, parc=0, of=0, od=0):
    return {"favorables": fav, "desfavorables": desf, "parciales": parc, "total": fav + desf + parc,
            "obligatorios_favorables": of, "obligatorios_desfavorables": od}


def test_sugerencia_por_jurisprudencia():
    assert exposicion.sugerir(None, UMBRALES)[0] == "POSIBLE"
    assert exposicion.sugerir(fila(desf=1, od=1), UMBRALES)[0] == "PROBABLE"      # obligatorio en contra manda
    assert exposicion.sugerir(fila(fav=1, desf=5, of=1), UMBRALES)[0] == "REMOTA"  # obligatorio a favor manda
    assert exposicion.sugerir(fila(fav=1, desf=1), UMBRALES)[0] == "POSIBLE"       # menos de 3 causas
    assert exposicion.sugerir(fila(fav=1, desf=3), UMBRALES)[0] == "PROBABLE"      # 75 % en contra
    assert exposicion.sugerir(fila(fav=2, desf=1, parc=1), UMBRALES)[0] == "POSIBLE"   # 37,5 % en contra
    assert exposicion.sugerir(fila(fav=10, desf=1), UMBRALES)[0] == "REMOTA"       # 9 % en contra


def test_exposicion_del_caso_semilla_y_calificacion(conn):
    migrar(conn, salida=io.StringIO())
    eid = cargar(conn)
    base = {"instancia": "CORTE_NACIONAL", "organo": "Pleno", "administracion": "SRI", "regla": "r", "fuente": "CNJ",
            "tipo": "PRECEDENTE_OBLIGATORIO"}
    precedentes.importar(conn, [{**base, "proceso": "Resolución 07-2016", "fecha": "2016-10-26",
                                 "resultado": "DESFAVORABLE",
                                 "causales": [{"causal": "bancarizacion", "resultado": "DESFAVORABLE"}]}], "prueba")

    e = exposicion.exposicion(conn, eid)

    banc = [x for x in e["glosas"] if x["causal"] == "Bancarización" and x["situacion"] == "EN_JUEGO"]
    assert banc and all(x["sugerida"] == "PROBABLE" for x in banc)   # la causal se cruza sin tildes ni mayúsculas
    aceptadas = [x for x in e["glosas"] if x["postura"] == "ACEPTA"]
    assert all(x["situacion"] == "ACEPTADA" for x in aceptadas)
    assert e["totales"]["ACEPTADO"] == sum(x["monto_en_juego"] for x in aceptadas)
    assert e["en_juego"] == e["totales"]["SIN_CALIFICAR"]                     # nada calificado todavía

    objetivo = banc[0]
    exposicion.calificar(conn, objetivo["id"], "POSIBLE", "Hay pagos con transferencia", "abogado")
    e2 = exposicion.exposicion(conn, eid)
    x = {y["id"]: y for y in e2["glosas"]}[objetivo["id"]]
    assert (x["calificacion"], x["sugerida"], x["calificado_por"]) == ("POSIBLE", "PROBABLE", "abogado")
    assert e2["totales"]["POSIBLE"] == objetivo["monto_en_juego"]
    assert e2["en_juego"] == e["en_juego"]
    assert conn.execute("select valor_nuevo from registro_cambio where campo = 'calificacion_nic37'").fetchone()[0] == "POSIBLE"
    with pytest.raises(ValueError):
        exposicion.calificar(conn, objetivo["id"], "SEGURA", None, "abogado")


def test_reporte_de_una_pagina(conn):
    migrar(conn, salida=io.StringIO())
    eid = cargar(conn)
    cid = conn.execute("select cliente_id from expediente where id = %s", (eid,)).fetchone()[0]
    r = reporte.reporte(conn, cid)
    caso = r["casos"][0]
    assert caso["borrador"] == Decimal("779380.98") and caso["glosas"] == 38
    assert r["total"]["en_juego"] == caso["en_juego"]
    assert reporte.reporte(conn, 999999) is None
