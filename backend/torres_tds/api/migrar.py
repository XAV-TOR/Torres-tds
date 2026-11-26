"""Aplica las migraciones pendientes de db/*.sql en orden y registra cuáles ya se aplicaron.

    python -m torres_tds.api.migrar          # lo ejecuta el contenedor al arrancar

Regla: una migración aplicada no se edita; los cambios van en un archivo nuevo con el número siguiente.
Si un archivo ya aplicado cambia, se avisa (su huella no coincide) y no se vuelve a aplicar.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import psycopg

from .db import dsn

DB = Path(os.environ.get("TORRES_TDS_MIGRACIONES", Path(__file__).resolve().parents[3] / "db"))


def migrar(conn, carpeta: Path = DB, salida=sys.stdout) -> list[str]:
    conn.execute("create table if not exists esquema_migracion (archivo text primary key, sha256 char(64) not null, "
                 "aplicada_en timestamptz not null default now())")
    hechas = dict(conn.execute("select archivo, sha256 from esquema_migracion").fetchall())
    aplicadas = []
    for f in sorted(carpeta.glob("*.sql")):
        sql = f.read_text(encoding="utf-8")
        sha = hashlib.sha256(sql.encode()).hexdigest()
        if f.name in hechas:
            if hechas[f.name] != sha:
                print(f"  AVISO: {f.name} cambió después de aplicarse; cree una migración nueva", file=salida)
            continue
        with conn.transaction():
            conn.execute(sql)
            conn.execute("insert into esquema_migracion (archivo, sha256) values (%s, %s)", (f.name, sha))
        aplicadas.append(f.name)
        print(f"  aplicada: {f.name}", file=salida)
    return aplicadas


if __name__ == "__main__":
    with psycopg.connect(dsn(), autocommit=True) as conn:
        hechas = migrar(conn)
        print(f"migraciones aplicadas: {len(hechas)}")
