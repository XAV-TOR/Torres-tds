"""Migraciones + caso semilla + indicadores, sobre una base de prueba vacía.

Requiere TORRES_TDS_DB_PRUEBAS (p. ej. postgresql://torres:torres_local_dev@localhost:5433/postgres): la prueba crea
y borra su propia base de datos.
"""

import io
import os
import uuid
from decimal import Decimal

import psycopg
import pytest

from torres_tds.api.migrar import migrar
from torres_tds.glosas.resumen import resumen
from torres_tds.semilla.caso import cargar

URL = os.environ.get("TORRES_TDS_DB_PRUEBAS")
pytestmark = pytest.mark.skipif(not URL, reason="defina TORRES_TDS_DB_PRUEBAS para las pruebas con base de datos")


@pytest.fixture()
def conn():
    nombre = f"tds_prueba_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f'create database "{nombre}"')
    url = psycopg.conninfo.make_conninfo(URL, dbname=nombre)
    try:
        with psycopg.connect(url, autocommit=True) as c:
            yield c
    finally:
        with psycopg.connect(URL, autocommit=True) as admin:
            admin.execute(f'drop database "{nombre}" with (force)')


def test_migraciones_idempotentes(conn):
    assert migrar(conn, salida=io.StringIO()) == ["001_nucleo.sql"]
    assert migrar(conn, salida=io.StringIO()) == []
    assert conn.execute("select count(*) from etapa").fetchone()[0] == 11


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
