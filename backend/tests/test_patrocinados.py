"""Panel por patrocinado: caducidad desde la declaración, alertas, pendientes, conflictos y precedentes."""

import io
import os
from datetime import date

import pytest

from torres_tds.api.migrar import migrar
from torres_tds.patrocinados import panel, precedentes
from torres_tds.procesos.importar import importar

pytestmark = pytest.mark.skipif(not os.environ.get("TORRES_TDS_DB_PRUEBAS"), reason="defina TORRES_TDS_DB_PRUEBAS")

CLIENTE = {"ruc": "0999999997001", "razon_social": "PATROCINADA DE PRUEBA S.A."}
IR = "Impuesto a la Renta"


def preparar(conn):
    migrar(conn, salida=io.StringIO())
    importar(conn, {"cliente": CLIENTE, "expediente": {"impuesto": IR, "ejercicio": 2023},
                    "orden": {"numero": "ORD-1", "notificacion": "2026-08-21"},
                    "actos": [{"clave": "req", "etapa": "REQUERIMIENTO", "numero": "REQ-1", "notificacion": "2026-11-20",
                               "plazo_dias": 6, "items": [{"numero": "1", "descripcion": "Mayor contable"}]}]}, "prueba")
    return panel.importar_ficha(conn, {
        "cliente": CLIENTE,
        "declaraciones": [{"impuesto": IR, "ejercicio": 2023, "serial": "1", "fecha_presentacion": "2024-04-11"},
                          {"impuesto": IR, "ejercicio": 2024, "serial": "2", "fecha_presentacion": "2025-04-10"}],
        "contrapartes": [{"nombre": "EMPRESA CONTRARIA EP", "relacion": "la demanda en el juicio X"}],
        "tareas": [{"impuesto": IR, "ejercicio": 2023, "descripcion": "Pedir copia certificada", "vence": "2026-11-20"}],
    }, "prueba")


def test_caducidad_tres_anios_desde_la_declaracion_e_interrupcion_por_la_orden(conn):
    cid = preparar(conn)["cliente_id"]
    cad = {c["ejercicio"]: c for c in panel.caducidades(conn, cid, date(2026, 11, 27))}
    assert cad[2024]["caduca"] == date(2028, 4, 10) and cad[2024]["estado"] == "ABIERTA"
    assert cad[2023]["estado"] == "INTERRUMPIDA"                 # hay expediente con orden de determinación


def test_alertas_por_nivel(conn):
    preparar(conn)
    al = panel.alertas(conn, date(2026, 11, 27))
    tipos = {(a["tipo"], a["nivel"]) for a in al}
    assert ("PLAZO", "ROJO") in tipos                             # 6 días hábiles desde el 20-nov vencen el 30-nov
    assert ("ITEMS", "AMBAR") in tipos and ("PENDIENTE", "ROJO") in tipos and ("CADUCIDAD", "INFO") in tipos
    assert al[0]["nivel"] == "ROJO"
    assert panel.importar_ficha(conn, {"cliente": CLIENTE, "declaraciones": [], "tareas": [
        {"impuesto": IR, "ejercicio": 2023, "descripcion": "Pedir copia certificada"}]}, "prueba")["tareas"] == 0


def test_conflicto_de_intereses(conn):
    preparar(conn)
    assert panel.conflictos(conn, "contraria")[0]["patrocinado"] == CLIENTE["razon_social"]
    assert panel.conflictos(conn, "nadie") == []


def test_precedentes_y_analitica_por_causal(conn):
    preparar(conn)
    base = {"instancia": "TRIBUNAL_DISTRITAL", "organo": "TDCT", "administracion": "SRI", "regla": "r", "fuente": "SATJE"}
    n = precedentes.importar(conn, [
        {**base, "proceso": "A", "fecha": "2025-01-10", "resultado": "FAVORABLE",
         "causales": [{"causal": "Bancarización", "resultado": "FAVORABLE"}]},
        {**base, "proceso": "B", "fecha": "2025-02-10", "resultado": "DESFAVORABLE",
         "causales": [{"causal": "Bancarización", "resultado": "DESFAVORABLE"},
                      {"causal": "Pérdida por robo", "resultado": "NO_RESUELTO"}]}], "prueba")
    assert n == 2
    fila = {c["causal"]: c for c in precedentes.por_causal(conn)}["Bancarización"]
    assert (fila["favorables"], fila["desfavorables"], fila["total"]) == (1, 1, 2)
    assert len(precedentes.listar(conn, "Pérdida por robo")) == 1


def test_precedente_obligatorio_derogado_no_cuenta(conn):
    preparar(conn)
    base = {"instancia": "CORTE_NACIONAL", "organo": "Pleno", "administracion": "SENAE", "regla": "r", "fuente": "CNJ",
            "tipo": "PRECEDENTE_OBLIGATORIO"}
    precedentes.importar(conn, [
        {**base, "proceso": "Resolución 05-2013", "fecha": "2013-07-10", "resultado": "DESFAVORABLE", "vigente": False,
         "derogado_por": "Resolución 10-2023", "causales": [{"causal": "Clasificación arancelaria", "resultado": "DESFAVORABLE"}]},
        {**base, "proceso": "Resolución 10-2023", "fecha": "2023-09-26", "resultado": "FAVORABLE",
         "causales": [{"causal": "Clasificación arancelaria", "resultado": "FAVORABLE"}]}], "prueba")
    fila = {c["causal"]: c for c in precedentes.por_causal(conn)}["Clasificación arancelaria"]
    assert (fila["favorables"], fila["desfavorables"], fila["obligatorios_favorables"]) == (1, 0, 1)
    assert precedentes.listar(conn)[0]["proceso"] == "Resolución 10-2023"      # vigentes y obligatorios primero
