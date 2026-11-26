"""Conexión a PostgreSQL por solicitud (autocommit: cada operación maneja su transacción)."""

from __future__ import annotations

import os

import psycopg


def dsn() -> str:
    valor = os.environ.get("TORRES_TDS_DB")
    if not valor:
        raise RuntimeError("defina TORRES_TDS_DB (p. ej. postgresql://torres:...@localhost:5433/torres_tds)")
    return valor


def conexion():
    """Dependencia de FastAPI: una conexión por solicitud, cerrada al terminar."""
    with psycopg.connect(dsn(), autocommit=True) as conn:
        yield conn
