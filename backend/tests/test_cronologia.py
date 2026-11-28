"""Expediente desde la orden: importación, plazos con ampliación, ítems del requerimiento y bitácora.

Caso ficticio con la misma secuencia de un proceso real: orden → requerimiento (12 días) → pedido de ampliación →
oficio que concede 6 días → entrega parcial dentro del plazo ampliado → acta de recepción.
"""

import io
import os
from datetime import date

import pytest

from torres_tds.api.migrar import migrar
from torres_tds.procesos import cronologia
from torres_tds.procesos.importar import importar

URL = os.environ.get("TORRES_TDS_DB_PRUEBAS")

pytestmark = pytest.mark.skipif(not URL, reason="defina TORRES_TDS_DB_PRUEBAS para las pruebas con base de datos")

CASO = {
    "cliente": {"ruc": "0999999998001", "razon_social": "EMPRESA DE PRUEBA CIA. LTDA."},
    "representantes": [
        {"nombre": "REPRESENTANTE ANTERIOR", "desde": "2020-01-01", "hasta": "2026-08-31", "fuente": "orden"},
        {"nombre": "REPRESENTANTE NUEVO", "desde": "2026-09-01", "fuente": "nombramiento"},
    ],
    "expediente": {"impuesto": "Impuesto a la Renta", "ejercicio": 2023, "administracion": "SRI Zonal 6",
                   "auditor_responsable": "AUDITORA RESPONSABLE", "auditor_alterno": "AUDITORA ALTERNA"},
    "orden": {"numero": "ORD-0001", "emision": "2026-08-21", "notificacion": "2026-08-21"},
    "actos": [
        {"clave": "req", "etapa": "REQUERIMIENTO", "numero": "REQ-0037", "emision": "2026-09-03",
         "notificacion": "2026-09-03", "plazo_dias": 12, "plazo_fuente": "otorgó el plazo de 12 (doce) días hábiles",
         "items": [
             {"numero": "1", "descripcion": "Base de datos contable 2023"},
             {"numero": "1.1", "descripcion": "Diario contable (cabecera y detalle)"},
             {"numero": "2", "descripcion": "Balances y estado de resultados"},
             {"numero": "6", "descripcion": "Auxiliar de compras locales", "casilla": "7004",
              "monto_referencia": 627515.51},
             {"numero": "10", "descripcion": "Ítem de numeración alta para probar el orden"},
         ]},
        {"clave": "pedido", "etapa": "ESCRITO", "origen": "CONTRIBUYENTE", "tramite": "TR-0001",
         "fecha": "2026-09-21", "asunto": "Solicitud de ampliación de plazo", "firmado_por": "REPRESENTANTE NUEVO",
         "responde_a": "req"},
        {"clave": "amp", "etapa": "OFICIO", "numero": "OF-0015", "emision": "2026-09-21",
         "notificacion": "2026-09-21", "plazo_dias": 6, "amplia": "req", "responde_a": "pedido",
         "asunto": "Ampliación de plazo (acepta parcialmente)"},
        {"clave": "entrega", "etapa": "ESCRITO", "origen": "CONTRIBUYENTE", "tramite": "TR-0002",
         "fecha": "2026-09-29", "asunto": "Entrega parcial y observaciones", "firmado_por": "REPRESENTANTE NUEVO",
         "responde_a": "req", "cumple_plazo_de": "amp"},
        {"clave": "acta", "etapa": "ACTA_RECEPCION", "numero": "ACT-0035", "emision": "2026-09-30",
         "responde_a": "entrega"},
    ],
}


def test_importar_caso_y_cronologia(conn):
    migrar(conn, salida=io.StringIO())
    r = importar(conn, CASO, "prueba")
    assert r["actos_nuevos"] == 5
    assert importar(conn, CASO, "prueba")["actos_nuevos"] == 0           # idempotente

    crono = cronologia.cronologia(conn, r["expediente_id"], hoy=date(2026, 10, 15))
    assert [c["etapa"] for c in crono] == ["ORDEN", "REQUERIMIENTO", "ESCRITO", "OFICIO", "ESCRITO", "ACTA_RECEPCION"]
    req = next(c for c in crono if c["etapa"] == "REQUERIMIENTO")
    amp = next(c for c in crono if c["etapa"] == "OFICIO")
    assert req["vencimiento"] == date(2026, 9, 21) and req["estado_plazo"] == "AMPLIADO"
    assert amp["vencimiento"] == date(2026, 9, 29) and amp["estado_plazo"] == "CUMPLIDO"
    assert amp["ampliacion_de"] == req["plazo_id"]


def test_ampliacion_mayor_a_la_mitad_se_rechaza(conn):
    migrar(conn, salida=io.StringIO())
    malo = {**CASO, "orden": {**CASO["orden"], "numero": "ORD-0002"},
            "actos": [CASO["actos"][0], {**CASO["actos"][2], "plazo_dias": 8, "responde_a": None}]}
    with pytest.raises(ValueError, match="mitad"):
        importar(conn, malo, "prueba")


def test_items_y_bitacora(conn):
    migrar(conn, salida=io.StringIO())
    exp = importar(conn, CASO, "prueba")["expediente_id"]
    lista = cronologia.items(conn, exp)
    assert [i["numero"] for i in lista] == ["1", "1.1", "2", "6", "10"]
    assert lista[3]["casilla"] == "7004" and str(lista[3]["monto_referencia"]) == "627515.51"

    entrega = conn.execute("select id from acto where tramite = 'TR-0002'").fetchone()[0]
    cronologia.actualizar_item(conn, lista[3]["id"], {"estado": "PARCIAL", "entregado_en": entrega,
                                                      "observacion": "faltan egresos de banco"}, "abogado")
    with pytest.raises(ValueError):
        cronologia.actualizar_item(conn, lista[3]["id"], {"estado": "INVENTADO"}, "abogado")

    item = cronologia.items(conn, exp)[3]
    assert item["estado"] == "PARCIAL" and item["tramite_entrega"] == "TR-0002"
    cambios = [h for h in cronologia.historial(conn, exp) if h["tabla"] == "requerimiento_item" and h["campo"]]
    assert {h["campo"] for h in cambios} == {"estado", "entregado_en", "observacion"}
    assert all(h["usuario"] == "abogado" for h in cambios)
    assert next(h for h in cambios if h["campo"] == "estado")["anterior"] == "POR_VERIFICAR"


def test_nuevo_feriado_recalcula_el_plazo_y_queda_en_bitacora(conn):
    from torres_tds.plazos.recalcular import recalcular

    migrar(conn, salida=io.StringIO())
    exp = importar(conn, CASO, "prueba")["expediente_id"]
    plazo = conn.execute("select p.id, p.vencimiento from plazo p join acto a on a.id = p.acto_id "
                         "where a.expediente_id = %s and p.ampliacion_de is null", (exp,)).fetchone()
    assert plazo[1] == date(2026, 9, 21)
    assert recalcular(conn) == []                                  # sin cambios en el calendario no toca nada
    conn.execute("insert into feriado (fecha, ambito, descripcion) values ('2026-09-10', 'NACIONAL', 'prueba')")
    assert recalcular(conn)[0] == (plazo[0], date(2026, 9, 21), date(2026, 9, 22))
    assert conn.execute("select valor_anterior, valor_nuevo from registro_cambio where tabla = 'plazo' and "
                        "registro_id = %s order by id desc limit 1", (plazo[0],)).fetchone() == ("2026-09-21", "2026-09-22")


def test_reimportar_completa_notificacion_y_plazo_sin_sobrescribir(conn):
    migrar(conn, salida=io.StringIO())
    caso = {**CASO, "actos": [{"clave": "final", "etapa": "ACTA_FINAL", "numero": "AF-1", "emision": "2023-09-22"}]}
    exp = importar(conn, caso, "prueba")["expediente_id"]
    caso["actos"] = [{"clave": "final", "etapa": "ACTA_FINAL", "numero": "AF-1", "emision": "2023-09-22",
                      "notificacion": "2023-09-22", "plazo_dias": 60, "plazo_fuente": "art. 306 COGEP"},
                     {"clave": "dem", "etapa": "DEMANDA", "origen": "CONTRIBUYENTE", "numero": "JUICIO-1",
                      "fecha": "2023-12-18", "cumple_plazo_de": "final"},
                     {"clave": "aud", "etapa": "AUDIENCIA", "origen": "TRIBUNAL", "numero": "JUICIO-1 · juicio",
                      "fecha": "2025-03-31"}]
    assert importar(conn, caso, "prueba")["actos_nuevos"] == 2
    filas = {f["etapa"]: f for f in cronologia.cronologia(conn, exp, hoy=date(2026, 11, 27))}
    # 60 días hábiles desde el 22-sep-2023 con los feriados de 2023 (9-oct, 2 y 3-nov) vencen el 20-dic-2023
    assert filas["ACTA_FINAL"]["vencimiento"] == date(2023, 12, 20)
    assert filas["ACTA_FINAL"]["estado_plazo"] == "CUMPLIDO"
    assert filas["AUDIENCIA"]["origen"] == "TRIBUNAL"
