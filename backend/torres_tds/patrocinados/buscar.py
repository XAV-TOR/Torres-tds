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
    """Precedentes para una glosa, en tres niveles de confianza:

    1. CAUSAL: la ficha tiene la misma causal que la glosa (sin importar tildes ni mayúsculas).
    2. TEMA: la ficha contiene todas las palabras de la causal («Sin sustento documental» → «sustento documental»).
    3. PALABRAS: solo comparte algunas palabras del concepto; es una pista, no un precedente seguro.
    """
    g = conn.execute("select concepto, causal, base_legal from glosa where id = %s", (glosa_id,)).fetchone()
    if not g:
        raise ValueError("glosa no encontrada")
    concepto, causal, base = g
    tema = " ".join(w for w in (causal or "").split() if w.lower() not in ("sin", "no", "con"))
    filas = conn.execute(
        f"""with q as (select websearch_to_tsquery('es', %(tema)s) as tema,
                              nullif(replace(plainto_tsquery('es', %(txt)s)::text, '&', '|'), '')::tsquery as palabras),
            m as (
              select p.*, case
                       when exists (select 1 from precedente_causal k where k.precedente_id = p.id
                                    and lower(unaccent(k.causal)) = lower(unaccent(%(c)s))) then 'CAUSAL'
                       when numnode(q.tema) > 0 and p.busqueda @@ q.tema then 'TEMA'
                       when p.busqueda @@ q.palabras then 'PALABRAS' end as motivo,
                     ts_rank_cd(p.busqueda, coalesce(q.palabras, q.tema)) as r, q.palabras as qp
              from precedente p, q where p.vigente)
            select {RESUMEN.replace('p.', 'm.')}, m.r,
                   ts_headline('es', coalesce(m.regla, '') || ' — ' || coalesce(m.resumen, ''), coalesce(m.qp, to_tsquery('es', '')),
                               'StartSel=«, StopSel=», MaxWords=35, MinWords=15, MaxFragments=2'),
                   m.motivo
            from m left join causa c on c.id = m.causa_id
            where m.motivo is not null
            order by case m.motivo when 'CAUSAL' then 0 when 'TEMA' then 1 else 2 end, (m.tipo = 'PRECEDENTE_OBLIGATORIO') desc,
                     m.r desc, m.fecha desc limit %(l)s""",
        {"tema": tema, "txt": " ".join(x for x in (causal, concepto, base) if x), "c": causal or "", "l": limite}).fetchall()
    salida = []
    for f in filas:
        d = _fila(f[:-1])
        d["motivo"] = f[-1]
        salida.append(d)
    return {"glosa": {"id": glosa_id, "concepto": concepto, "causal": causal}, "precedentes": salida}


def _fila(f) -> dict:
    d = dict(zip(CLAVES, f))
    d["relevancia"] = round(float(d["relevancia"] or 0), 3)
    return d
