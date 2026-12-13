"""Migraciones + caso semilla + indicadores, sobre una base de prueba vacía.

Requiere TORRES_TDS_DB_PRUEBAS (p. ej. postgresql://torres:torres_local_dev@localhost:5433/postgres): la prueba crea
y borra su propia base de datos.
"""

import io
import os
from decimal import Decimal

import pytest

from torres_tds.api.migrar import migrar
from torres_tds.glosas.resumen import resumen
from torres_tds.semilla.caso import cargar

URL = os.environ.get("TORRES_TDS_DB_PRUEBAS")
pytestmark = pytest.mark.skipif(not URL, reason="defina TORRES_TDS_DB_PRUEBAS para las pruebas con base de datos")


def test_migraciones_idempotentes(conn):
    assert migrar(conn, salida=io.StringIO()) == ["001_nucleo.sql", "002_cronologia_requerimientos.sql", "003_nombre_requerimiento.sql",
                                                    "004_feriados_2023_2025.sql", "005_glosa_sin_borrador.sql",
                                                    "006_etapa_judicial.sql",
                                                    "007_patrocinados_precedentes.sql",
                                                    "008_precedente_obligatorio.sql", "009_por_conseguir.sql", "010_feriados_locales.sql", "011_actualizar_feriados.sql", "012_causa.sql", "013_busqueda.sql", "014_exposicion.sql"]
    assert migrar(conn, salida=io.StringIO()) == []
    assert conn.execute("select count(*) from etapa").fetchone()[0] == 18


def test_caso_semilla_cuadra_con_la_matriz(conn):
    migrar(conn, salida=io.StringIO())
    expediente = cargar(conn)
    assert cargar(conn) == expediente            # idempotente

    r = resumen(conn, expediente)
    assert r["glosas"] == 38
    assert r["conciliacion_borrador"] == Decimal("779380.98")
    assert r["conciliacion_final_confirmado"] == Decimal("642574.80")
    assert r["conciliacion_por_confirmar"] == Decimal("75334.72")
    assert r["conciliacion_final_estimado"] == Decimal("717909.52")
    assert r["desvanecido"] == Decimal("61471.46")
    assert r["porcentaje_desvanecido"] == Decimal("7.9")
    assert r["glosas_por_confirmar"] == 5
    assert r["por_causal"]["Bancarización"]["desvanecido"] == Decimal("59616.06")


def test_estados_por_glosa(conn):
    migrar(conn, salida=io.StringIO())
    expediente = cargar(conn)
    estados = dict(conn.execute(
        "select estado, count(*) from glosa_estado where expediente_id = %s group by estado", (expediente,)).fetchall())
    assert estados["DESVANECIDA"] == 3
    assert estados["REDUCIDA"] == 3
    assert estados["POR_CONFIRMAR"] == 5
    assert estados["RECLASIFICACION"] == 1
