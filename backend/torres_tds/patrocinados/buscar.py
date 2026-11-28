"""Buscador de jurisprudencia y precedentes sugeridos para cada glosa (texto completo de PostgreSQL, en español).

La búsqueda por significado (pgvector) vendrá después; esta ya resuelve tildes, plurales y variantes de palabras.
"""

from __future__ import annotations

RESUMEN = """p.id, p.proceso, p.instancia, p.organo, p.fecha, p.resultado, p.regla, p.tipo, p.vigente,
             (select string_agg(k.causal, ', ' order by k.causal) from precedente_causal k where k.precedente_id = p.id),
             c.estado"""
CLAVES = ("id", "proceso", "instancia", "organo", "fecha", "resultado", "regla", "tipo", "vigente", "causales",
          "estado_causa", "relevancia", "fragmento")
FRAGMENTO = """ts_headline('es', coalesce(p.regla, '') || ' — ' || coalesce(p.resumen, ''), {q},
                           'StartSel=«, StopSel=», MaxWords=35, MinWords=15, MaxFragments=2')"""


def buscar(conn, texto: str, limite: int = 20) -> list[dict]:
    """Todas las palabras deben aparecer (admite comillas para frases y «-palabra» para excluir)."""
    if not texto.strip():
        return []
    q = "websearch_to_tsquery('es', %(t)s)"
    filas = conn.execute(
        f"""select {RESUMEN}, ts_rank_cd(p.busqueda, {q}) as r, {FRAGMENTO.format(q=q)}
            from precedente p left join causa c on c.id = p.causa_id
            where p.busqueda @@ {q}
            order by p.vigente desc, r desc, p.fecha desc limit %(l)s""", {"t": texto, "l": limite}).fetchall()
    return [_fila(f) for f in filas]


def sugeridos(conn, glosa_id: int, limite: int = 5) -> dict:
    """Precedentes para una glosa: primero los de la misma causal; luego los que más palabras comparten con ella."""
    g = conn.execute("select concepto, causal, base_legal from glosa where id = %s", (glosa_id,)).fetchone()
    if not g:
        raise ValueError("glosa no encontrada")
    concepto, causal, base = g
    texto = " ".join(x for x in (causal, concepto, base) if x)
    # cualquiera de las palabras sirve (|), y pesa más la que aparece en la regla o la causal
    q = "nullif(replace(plainto_tsquery('es', %(t)s)::text, '&', '|'), '')::tsquery"
    filas = conn.execute(
        f"""select {RESUMEN},
                   ts_rank_cd(p.busqueda, {q}) + case when exists (select 1 from precedente_causal k where
                       k.precedente_id = p.id and lower(unaccent(k.causal)) = lower(unaccent(%(c)s))) then 1 else 0 end as r,
                   {FRAGMENTO.format(q=q)}
            from precedente p left join causa c on c.id = p.causa_id
            where p.vigente and (p.busqueda @@ {q} or exists (select 1 from precedente_causal k where
                  k.precedente_id = p.id and lower(unaccent(k.causal)) = lower(unaccent(%(c)s))))
            order by r desc, (p.tipo = 'PRECEDENTE_OBLIGATORIO') desc, p.fecha desc limit %(l)s""",
        {"t": texto, "c": causal or "", "l": limite}).fetchall()
    return {"glosa": {"id": glosa_id, "concepto": concepto, "causal": causal}, "precedentes": [_fila(f) for f in filas]}


def _fila(f) -> dict:
    d = dict(zip(CLAVES, f))
    d["relevancia"] = round(float(d["relevancia"] or 0), 3)
    return d
