"""Lista «Por conseguir» y contraste con buscadores externos.

Los buscadores externos (La Corte Dice, Lexis) son radar y control, nunca fuente: de ellos solo se anota, caso por
caso, el número de proceso y hechos verificables (resultado, fecha, órgano). El texto sale de la fuente oficial y la
ficha la redacta la firma.
"""

from __future__ import annotations

from ..procesos.cronologia import bitacora

FUENTES = ("LA_CORTE_DICE", "LEXIS", "SATJE", "REGISTRO_OFICIAL", "CNJ", "BANDEJA", "OTRA")
EXTERNAS = ("LA_CORTE_DICE", "LEXIS", "OTRA")      # las que sirven para contrastar
CLAVES = ("id", "proceso", "causal", "fuente_hallazgo", "resultado_externo", "nota", "estado", "archivo", "huella",
          "propuesta", "precedente_id", "anotado_por", "creado_en")


def normalizar_proceso(p: str) -> str:
    """01501202300088 o 01501-2023-00088 → 01501-2023-00088 (la forma del SATJE)."""
    d = "".join(ch for ch in p if ch.isdigit())
    if len(d) >= 12 and not any(ch.isalpha() for ch in p):
        return f"{d[:5]}-{d[5:9]}-{d[9:].zfill(5)}"
    return p.strip()


def anotar(conn, filas: list[dict], usuario: str) -> int:
    """Agrega sentencias a la lista. Si ya estaban, completa lo que faltaba (sin pisar lo que ya tenían)."""
    nuevos = 0
    with conn.transaction():
        for f in filas:
            fuente = f.get("fuente_hallazgo", "OTRA")
            if fuente not in FUENTES:
                raise ValueError(f"fuente desconocida: {fuente}")
            r = conn.execute(
                """insert into sentencia_pendiente (proceso, causal, fuente_hallazgo, resultado_externo, nota, anotado_por)
                   values (%s, %s, %s, %s, %s, %s)
                   on conflict (proceso) do update set
                       causal = coalesce(sentencia_pendiente.causal, excluded.causal),
                       resultado_externo = coalesce(sentencia_pendiente.resultado_externo, excluded.resultado_externo),
                       fuente_hallazgo = case when sentencia_pendiente.fuente_hallazgo = 'BANDEJA'
                                              then excluded.fuente_hallazgo else sentencia_pendiente.fuente_hallazgo end,
                       nota = coalesce(sentencia_pendiente.nota, excluded.nota)
                   returning id, (xmax = 0)""",
                (normalizar_proceso(f["proceso"]), f.get("causal") or None, fuente, f.get("resultado_externo") or None,
                 f.get("nota") or None, usuario)).fetchone()
            if r[1]:
                nuevos += 1
                bitacora(conn, "sentencia_pendiente", r[0], None, None, f["proceso"], usuario)
            # si la ficha ya existe, el resultado externo se registra de una vez como contraste
            _contrastar_si_hay_ficha(conn, r[0], usuario)
    return nuevos


def listar(conn, estado: str | None = None) -> list[dict]:
    filtro, args = ("where estado = %s", (estado,)) if estado else ("", ())
    filas = conn.execute(f"select {', '.join(CLAVES)} from sentencia_pendiente {filtro} "
                         "order by case estado when 'PENDIENTE' then 0 when 'DESCARGADA' then 1 when 'FICHADA' then 2 "
                         "when 'VALIDADA' then 3 else 4 end, creado_en", args).fetchall()
    return [dict(zip(CLAVES, f)) for f in filas]


def descartar(conn, pendiente_id: int, usuario: str, nota: str | None = None) -> None:
    conn.execute("update sentencia_pendiente set estado = 'DESCARTADA', nota = coalesce(%s, nota) where id = %s",
                 (nota, pendiente_id))
    bitacora(conn, "sentencia_pendiente", pendiente_id, "estado", None, "DESCARTADA", usuario)


def al_fichar(conn, precedente_id: int, proceso: str, usuario: str) -> None:
    """Se llama al crear una ficha: cierra el pendiente, hereda el archivo oficial y registra el contraste."""
    fila = conn.execute(
        "update sentencia_pendiente set precedente_id = %s, estado = 'FICHADA' "
        "where proceso = %s and estado in ('PENDIENTE', 'DESCARGADA') returning id, archivo, huella",
        (precedente_id, normalizar_proceso(proceso))).fetchone()
    if not fila:
        return
    if fila[1]:
        conn.execute("update precedente set archivo = coalesce(archivo, %s), huella = coalesce(huella, %s) where id = %s",
                     (fila[1], fila[2], precedente_id))
    _contrastar_si_hay_ficha(conn, fila[0], usuario)


def al_validar(conn, precedente_id: int) -> None:
    conn.execute("update sentencia_pendiente set estado = 'VALIDADA' where precedente_id = %s", (precedente_id,))


def _contrastar_si_hay_ficha(conn, pendiente_id: int, usuario: str) -> None:
    fila = conn.execute(
        "select s.fuente_hallazgo, s.resultado_externo, s.anotado_por, p.id from sentencia_pendiente s "
        "join precedente p on p.proceso = s.proceso where s.id = %s order by p.fecha desc limit 1",
        (pendiente_id,)).fetchone()
    if not fila:
        return
    fuente, resultado, anotado_por, precedente_id = fila
    conn.execute("update sentencia_pendiente set precedente_id = %s, "
                 "estado = case when estado in ('PENDIENTE', 'DESCARGADA') then 'FICHADA' else estado end where id = %s",
                 (precedente_id, pendiente_id))
    if resultado and fuente in EXTERNAS:
        contrastar(conn, precedente_id, fuente, "resultado", resultado, anotado_por or usuario)


def contrastar(conn, precedente_id: int, fuente: str, campo: str, valor: str, usuario: str,
               nota: str | None = None) -> None:
    """Anota lo que dice una fuente externa sobre una ficha; la vista precedente_discrepancia muestra si choca."""
    conn.execute(
        """insert into precedente_contraste (precedente_id, fuente, campo, valor_externo, revisado_por, nota)
           values (%s, %s, %s, %s, %s, %s)
           on conflict (precedente_id, fuente, campo) do update set valor_externo = excluded.valor_externo,
               revisado_por = excluded.revisado_por, revisado_en = current_date, nota = excluded.nota""",
        (precedente_id, fuente, campo, valor, usuario, nota))
    bitacora(conn, "precedente_contraste", precedente_id, campo, None, f"{fuente}: {valor}", usuario)


def discrepancias(conn) -> list[dict]:
    claves = ("id", "precedente_id", "proceso", "fuente", "campo", "valor_externo", "valor_propio", "revisado_por",
              "revisado_en", "nota")
    return [dict(zip(claves, f)) for f in conn.execute(
        f"select {', '.join(claves)} from precedente_discrepancia order by revisado_en desc").fetchall()]
