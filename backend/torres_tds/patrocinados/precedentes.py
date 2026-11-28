"""Base propia de precedentes: texto oficial de fuente pública y ficha con criterio Torres.

Cada precedente se enlaza a las mismas causales que usan las glosas, para que el sistema muestre, junto a una
glosa, cómo se ha resuelto esa causal y en qué tribunal. Una ficha sin `verificado_por` es un borrador.
"""

from __future__ import annotations

from datetime import date

from psycopg.types.json import Jsonb

from ..jurisprudencia import pendientes
from ..procesos.cronologia import bitacora

CLAVES = ("id", "proceso", "instancia", "organo", "ciudad", "fecha", "actor", "administracion", "materia", "resultado",
          "regla", "resumen", "fuente", "expediente_id", "verificado_por", "verificado_en", "tipo", "vigente",
          "derogado_por", "texto_oficial", "causa_id", "juez_ponente", "otros_jueces", "voto_salvado", "causal_casacion",
          "criterios", "jurisprudencia_citada")
CAUSA = ("id", "numero", "actor", "administracion", "materia", "tipo_accion", "cuantia", "objeto", "actos_impugnados",
         "estado", "expediente_id")
FIRMES = ("CONCLUIDA", "ARCHIVADA")
ORDEN_INSTANCIA = {"TRIBUNAL_DISTRITAL": 1, "CORTE_NACIONAL": 2, "CORTE_CONSTITUCIONAL": 3}


def causa_de(conn, proceso: str, datos: dict, usuario: str, expediente: int | None = None) -> int:
    """Busca o crea la causa del proceso y completa sus datos (lo nuevo se anota en la bitácora)."""
    fila = conn.execute(f"select {', '.join(CAUSA)} from causa where numero = %s", (proceso,)).fetchone()
    if not fila:
        cid = conn.execute("insert into causa (numero, expediente_id) values (%s, %s) returning id",
                           (proceso, expediente)).fetchone()[0]
        bitacora(conn, "causa", cid, None, None, proceso, usuario)
        actual = dict.fromkeys(CAUSA)
    else:
        cid, actual = fila[0], dict(zip(CAUSA, fila))
    for campo in CAUSA[2:]:
        nuevo = datos.get(campo)
        if campo == "expediente_id":
            nuevo = expediente
        if nuevo is not None and nuevo != actual[campo] and (actual[campo] in (None, "SIN_DATO") or campo == "estado"):
            conn.execute(f"update causa set {campo} = %s where id = %s", (nuevo, cid))
            bitacora(conn, "causa", cid, campo, actual[campo], nuevo, usuario)
    return cid


def importar(conn, precedentes: list[dict], usuario: str) -> int:
    nuevos = 0
    with conn.transaction():
        for p in precedentes:
            expediente = None
            if p.get("expediente"):
                e = p["expediente"]
                fila = conn.execute(
                    "select e.id from expediente e join cliente c on c.id = e.cliente_id "
                    "where c.ruc = %s and e.ejercicio = %s and e.impuesto = %s order by e.id limit 1",
                    (e["ruc"], e["ejercicio"], e["impuesto"])).fetchone()
                expediente = fila[0] if fila else None
            causa = None
            if p.get("tipo", "SENTENCIA") == "SENTENCIA":
                datos_causa = {"actor": p.get("actor") if p["instancia"] == "TRIBUNAL_DISTRITAL" else None,
                               "administracion": p["administracion"], "materia": p.get("materia"), **p.get("causa", {})}
                causa = causa_de(conn, p["proceso"], datos_causa, usuario, expediente)
            r = conn.execute(
                """insert into precedente (proceso, instancia, organo, ciudad, fecha, actor, administracion, materia,
                       resultado, regla, resumen, fuente, expediente_id, tipo, vigente, derogado_por, texto_oficial,
                       causa_id, juez_ponente, otros_jueces, voto_salvado, causal_casacion, criterios,
                       jurisprudencia_citada)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   on conflict (proceso, instancia, fecha) do nothing returning id""",
                (p["proceso"], p["instancia"], p["organo"], p.get("ciudad"), date.fromisoformat(p["fecha"]),
                 p.get("actor"), p["administracion"], p.get("materia"), p["resultado"], p["regla"], p.get("resumen"),
                 p["fuente"], expediente, p.get("tipo", "SENTENCIA"), p.get("vigente", True), p.get("derogado_por"),
                 p.get("texto_oficial"), causa, p.get("juez_ponente"), p.get("otros_jueces"), p.get("voto_salvado"),
                 p.get("causal_casacion"), Jsonb(p.get("criterios", [])),
                 Jsonb(p.get("jurisprudencia_citada", [])))).fetchone()
            if not r:
                continue
            for c in p.get("causales", []):
                conn.execute("insert into precedente_causal (precedente_id, causal, resultado, nota) values (%s, %s, %s, %s)",
                             (r[0], c["causal"], c["resultado"], c.get("nota")))
            bitacora(conn, "precedente", r[0], None, None, f"{p['proceso']} {p['fecha']}", usuario)
            pendientes.al_fichar(conn, r[0], p["proceso"], usuario)
            nuevos += 1
    return nuevos


def listar(conn, causal: str | None = None) -> list[dict]:
    filtro, args = ("where exists (select 1 from precedente_causal k where k.precedente_id = p.id and k.causal = %s)",
                    (causal,)) if causal else ("", ())
    salida = []
    for f in conn.execute(f"select {', '.join('p.' + c for c in CLAVES)} from precedente p {filtro} "
                          "order by p.vigente desc, (p.tipo = 'PRECEDENTE_OBLIGATORIO') desc, p.fecha desc", args).fetchall():
        d = dict(zip(CLAVES, f))
        d["causales"] = [dict(zip(("causal", "resultado", "nota"), k)) for k in conn.execute(
            "select causal, resultado, nota from precedente_causal where precedente_id = %s order by causal",
            (d["id"],)).fetchall()]
        discrepan = {k[0] for k in conn.execute(
            "select id from precedente_discrepancia where precedente_id = %s", (d["id"],)).fetchall()}
        d["contrastes"] = [dict(zip(("fuente", "campo", "valor_externo", "revisado_por"), k[1:]), discrepa=k[0] in discrepan)
                           for k in conn.execute("select id, fuente, campo, valor_externo, revisado_por "
                                                 "from precedente_contraste where precedente_id = %s order by fuente, campo",
                                                 (d["id"],)).fetchall()]
        salida.append(d)
    return salida


def por_causal(conn) -> list[dict]:
    """Analítica interna: cómo se ha resuelto cada causal, para medir la probabilidad antes de litigar.

    Cada causa cuenta una sola vez, con la decisión de su última instancia (si el tribunal ganó y la Corte Nacional
    casó, cuenta lo de la Corte). Las causas que siguen en trámite (tribunal, casación o Corte Constitucional) se cuentan también aparte como «no firmes».
    Los precedentes obligatorios vigentes se cuentan aparte porque vinculan a todos los jueces.
    """
    return [dict(zip(("causal", "favorables", "desfavorables", "parciales", "total", "no_firmes",
                      "obligatorios_favorables", "obligatorios_desfavorables"), f)) for f in conn.execute(
        """with ultima as (
               select distinct on (coalesce('c' || p.causa_id, 'p' || p.id), k.causal)
                      k.causal, k.resultado, p.tipo, c.estado
               from precedente_causal k join precedente p on p.id = k.precedente_id left join causa c on c.id = p.causa_id
               where p.vigente and k.resultado <> 'NO_RESUELTO'
               order by coalesce('c' || p.causa_id, 'p' || p.id), k.causal,
                        case p.instancia when 'CORTE_CONSTITUCIONAL' then 3 when 'CORTE_NACIONAL' then 2 else 1 end desc,
                        p.fecha desc)
           select causal, count(*) filter (where resultado = 'FAVORABLE'),
                  count(*) filter (where resultado = 'DESFAVORABLE'), count(*) filter (where resultado = 'PARCIAL'),
                  count(*),
                  count(*) filter (where estado in ('EN_TRIBUNAL', 'EN_CASACION', 'EN_CORTE_CONSTITUCIONAL')),
                  count(*) filter (where resultado = 'FAVORABLE' and tipo = 'PRECEDENTE_OBLIGATORIO'),
                  count(*) filter (where resultado = 'DESFAVORABLE' and tipo = 'PRECEDENTE_OBLIGATORIO')
           from ultima group by causal order by 5 desc, 1""").fetchall()]


def causas(conn) -> list[dict]:
    """Cada causa con sus instancias en orden y la decisión que manda (la de la última instancia)."""
    salida = []
    for f in conn.execute(f"select {', '.join(CAUSA)} from causa order by id desc").fetchall():
        c = dict(zip(CAUSA, f))
        c["cuantia"] = float(c["cuantia"]) if c["cuantia"] is not None else None
        c["instancias"] = [dict(zip(("id", "instancia", "organo", "fecha", "resultado"), x)) for x in conn.execute(
            "select id, instancia, organo, fecha, resultado from precedente where causa_id = %s order by fecha",
            (c["id"],)).fetchall()]
        c["instancias"].sort(key=lambda x: (ORDEN_INSTANCIA[x["instancia"]], x["fecha"]))
        c["decision_final"] = c["instancias"][-1]["resultado"] if c["instancias"] else None
        c["firme"] = c["estado"] in FIRMES
        salida.append(c)
    return salida


def actualizar_causa(conn, causa_id: int, datos: dict, usuario: str) -> None:
    fila = conn.execute(f"select {', '.join(CAUSA)} from causa where id = %s", (causa_id,)).fetchone()
    if not fila:
        raise ValueError("causa no encontrada")
    actual = dict(zip(CAUSA, fila))
    with conn.transaction():
        for campo in CAUSA[2:]:
            if campo in datos and campo != "expediente_id" and datos[campo] != actual[campo]:
                conn.execute(f"update causa set {campo} = %s where id = %s", (datos[campo], causa_id))
                bitacora(conn, "causa", causa_id, campo, actual[campo], datos[campo], usuario)


def verificar(conn, precedente_id: int, usuario: str) -> None:
    hoy = date.today()
    conn.execute("update precedente set verificado_por = %s, verificado_en = %s where id = %s",
                 (usuario, hoy, precedente_id))
    bitacora(conn, "precedente", precedente_id, "verificado_por", None, usuario, usuario)
    pendientes.al_validar(conn, precedente_id)
