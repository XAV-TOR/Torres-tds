"""Recalcula el vencimiento de los plazos cuando cambian los feriados (regla 3: los feriados son datos).

Corre al arrancar, después de las migraciones. Solo toca los plazos cuyo vencimiento cambia, y cada cambio queda
en la bitácora con el valor anterior y el nuevo.
"""

from __future__ import annotations

import psycopg

from ..api.db import dsn
from ..procesos.cronologia import Calendarios, bitacora
from .calendario import vencimiento

USUARIO = "sistema (calendario de feriados)"


def recalcular(conn) -> list[tuple[int, object, object]]:
    libres = Calendarios(conn)
    cambios = []
    for pid, inicio, dias, actual, canton in conn.execute(
            "select p.id, p.inicio, p.dias_habiles, p.vencimiento, coalesce(p.canton, e.canton) from plazo p "
            "join acto a on a.id = p.acto_id join expediente e on e.id = a.expediente_id "
            "where p.inicio is not null and p.dias_habiles is not null"
    ).fetchall():
        nuevo = vencimiento(inicio, dias, libres(canton))
        if nuevo != actual:
            conn.execute("update plazo set vencimiento = %s where id = %s", (nuevo, pid))
            bitacora(conn, "plazo", pid, "vencimiento", actual, nuevo, USUARIO)
            cambios.append((pid, actual, nuevo))
    return cambios


if __name__ == "__main__":
    with psycopg.connect(dsn(), autocommit=True) as conn:
        with conn.transaction():
            for pid, antes, despues in recalcular(conn):
                print(f"plazo {pid}: vencimiento {antes} -> {despues}")
