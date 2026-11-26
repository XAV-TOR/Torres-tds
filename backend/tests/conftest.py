"""Base de prueba compartida: cada prueba crea y borra su propia base de datos."""

import os
import uuid

import psycopg
import pytest

URL = os.environ.get("TORRES_TDS_DB_PRUEBAS")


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


