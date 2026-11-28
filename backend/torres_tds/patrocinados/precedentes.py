"""Base propia de precedentes: texto oficial de fuente pública y ficha con criterio Torres.

Cada precedente se enlaza a las mismas causales que usan las glosas, para que el sistema muestre, junto a una
glosa, cómo se ha resuelto esa causal y en qué tribunal. Una ficha sin `verificado_por` es un borrador.
"""

from __future__ import annotations

from datetime import date

from ..jurisprudencia import pendientes
from ..procesos.cronologia import bitacora

CLAVES = ("id", "proceso", "instancia", "organo", "ciudad", "fecha", "actor", "administracion", "materia", "resultado",
          "regla", "resumen", "fuente", "expediente_id", "verificado_por", "verificado_en", "tipo", "vigente",
          "derogado_por", "texto_oficial")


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
            r = conn.execute(
                """insert into precedente (proceso, instancia, organo, ciudad, fecha, actor, administracion, materia,
                       resultado, regla, resumen, fuente, expediente_id, tipo, vigente, derogado_por, texto_oficial)
                   values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                   on conflict (proceso, instancia, fecha) do nothing returning id""",
                (p["proceso"], p["instancia"], p["organo"], p.get("ciudad"), date.fromisoformat(p["fecha"]),
                 p.get("actor"), p["administracion"], p.get("materia"), p["resultado"], p["regla"], p.get("resumen"),
                 p["fuente"], expediente, p.get("tipo", "SENTENCIA"), p.get("vigente", True), p.get("derogado_por"),
                 p.get("texto_oficial"))).fetchone()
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

    Solo cuentan los precedentes vigentes; los obligatorios se cuentan aparte porque vinculan a todos los jueces.
    """
    return [dict(zip(("causal", "favorables", "desfavorables", "parciales", "total", "obligatorios_favorables",
                      "obligatorios_desfavorables"), f)) for f in conn.execute(
        """select k.causal, count(*) filter (where k.resultado = 'FAVORABLE'),
                  count(*) filter (where k.resultado = 'DESFAVORABLE'), count(*) filter (where k.resultado = 'PARCIAL'),
                  count(*) filter (where k.resultado <> 'NO_RESUELTO'),
                  count(*) filter (where k.resultado = 'FAVORABLE' and p.tipo = 'PRECEDENTE_OBLIGATORIO'),
                  count(*) filter (where k.resultado = 'DESFAVORABLE' and p.tipo = 'PRECEDENTE_OBLIGATORIO')
           from precedente_causal k join precedente p on p.id = k.precedente_id where p.vigente
           group by k.causal order by 5 desc, 1""").fetchall()]


def verificar(conn, precedente_id: int, usuario: str) -> None:
    hoy = date.today()
    conn.execute("update precedente set verificado_por = %s, verificado_en = %s where id = %s",
                 (usuario, hoy, precedente_id))
    bitacora(conn, "precedente", precedente_id, "verificado_por", None, usuario, usuario)
    pendientes.al_validar(conn, precedente_id)
