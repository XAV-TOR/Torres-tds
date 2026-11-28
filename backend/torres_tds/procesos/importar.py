"""Carga un expediente completo desde un JSON (los actos tal como constan en los documentos del SRI).

El JSON vive fuera del repositorio (datos de clientes). Formato:

{
  "cliente": {"ruc": "...", "razon_social": "..."},
  "representantes": [{"nombre": "...", "identificacion": "...", "desde": "2026-01-01", "hasta": null, "fuente": "..."}],
  "expediente": {"impuesto": "Impuesto a la Renta", "ejercicio": 2023, "administracion": "SRI Zonal 6",
                 "auditor_responsable": "...", "auditor_alterno": "...", "contador_ejercicio": "...", "contador_actual": "..."},
  "orden": {"numero": "...", "emision": "2026-08-21", "notificacion": "2026-08-21"},
  "actos": [
    {"clave": "req37", "etapa": "REQUERIMIENTO", "numero": "...", "notificacion": "2026-09-03", "plazo_dias": 12,
     "items": [{"numero": "1", "descripcion": "...", "monto_referencia": null}]},
    {"clave": "amp", "etapa": "OFICIO", "numero": "...", "notificacion": "...", "plazo_dias": 6,
     "amplia": "req37", "responde_a": "esc1"},
    {"clave": "esc1", "etapa": "ESCRITO", "origen": "CONTRIBUYENTE", "tramite": "...", "fecha": "...",
     "firmado_por": "...", "responde_a": "req37", "cumple_plazo_de": "req37"}
  ]
}

`clave` permite que un acto se refiera a otro (responde_a, amplia, cumple_plazo_de) sin conocer sus ids.
"""

from __future__ import annotations

from datetime import date

from . import cronologia


def _fecha(valor: str | None) -> date | None:
    return date.fromisoformat(valor) if valor else None


def importar(conn, datos: dict, usuario: str) -> dict:
    c, e, o = datos["cliente"], datos["expediente"], datos["orden"]
    with conn.transaction():
        expediente = cronologia.abrir_expediente(
            conn, ruc=c["ruc"], razon_social=c["razon_social"], impuesto=e["impuesto"], ejercicio=e["ejercicio"],
            administracion=e.get("administracion"), orden_numero=o["numero"], orden_emision=_fecha(o.get("emision")),
            orden_notificacion=_fecha(o.get("notificacion")), auditor_responsable=e.get("auditor_responsable"),
            auditor_alterno=e.get("auditor_alterno"), contador_ejercicio=e.get("contador_ejercicio"),
            contador_actual=e.get("contador_actual"), usuario=usuario)
        cliente = conn.execute("select cliente_id from expediente where id = %s", (expediente,)).fetchone()[0]
        if e.get("canton"):          # antes de los actos: sus plazos se cuentan con los feriados de ese cantón
            cronologia.fijar_canton(conn, expediente, e["canton"], usuario)

        for r in datos.get("representantes", []):
            ya = conn.execute("select 1 from representante where cliente_id = %s and nombre = %s and desde is not distinct from %s",
                              (cliente, r["nombre"], _fecha(r.get("desde")))).fetchone()
            if not ya:
                conn.execute("insert into representante (cliente_id, nombre, identificacion, desde, hasta, fuente) "
                             "values (%s, %s, %s, %s, %s, %s)",
                             (cliente, r["nombre"], r.get("identificacion"), _fecha(r.get("desde")),
                              _fecha(r.get("hasta")), r.get("fuente")))

        claves: dict[str, int] = {}
        plazos: dict[str, int] = {}
        nuevos = 0
        for a in datos.get("actos", []):
            ya = conn.execute(
                "select id from acto where expediente_id = %s and etapa = %s and "
                "coalesce(numero, '') = coalesce(%s, '') and coalesce(tramite, '') = coalesce(%s, '')",
                (expediente, a["etapa"], a.get("numero"), a.get("tramite"))).fetchone()
            if ya:
                acto = ya[0]
                cronologia.completar_acto(conn, acto, usuario=usuario, fecha_notificacion=_fecha(a.get("notificacion")),
                                          plazo_dias=a.get("plazo_dias") if not a.get("amplia") else None,
                                          plazo_fuente=a.get("plazo_fuente"))
            else:
                fecha = _fecha(a.get("fecha") or a.get("emision"))
                acto = cronologia.registrar_acto(
                    conn, expediente_id=expediente, etapa=a["etapa"], numero=a.get("numero"), asunto=a.get("asunto"),
                    origen=a.get("origen", "SRI"), tramite=a.get("tramite"), firmado_por=a.get("firmado_por"),
                    responde_a=claves.get(a.get("responde_a")), fecha_emision=fecha,
                    fecha_notificacion=_fecha(a.get("notificacion")) or (fecha if a.get("origen") == "CONTRIBUYENTE" else None),
                    plazo_dias=a.get("plazo_dias"), plazo_fuente=a.get("plazo_fuente"),
                    amplia_plazo_de=plazos.get(a.get("amplia")), usuario=usuario)
                nuevos += 1
            claves[a["clave"]] = acto
            p = conn.execute("select id from plazo where acto_id = %s", (acto,)).fetchone()
            if p:
                plazos[a["clave"]] = p[0]
            if a.get("items"):
                cronologia.agregar_items(conn, acto, a["items"], usuario)
            if a.get("cumple_plazo_de") and a["cumple_plazo_de"] in plazos:
                cumplido = conn.execute("select cumplido_en from plazo where id = %s",
                                        (plazos[a["cumple_plazo_de"]],)).fetchone()[0]
                if cumplido is None:
                    cronologia.cumplir_plazo(conn, plazos[a["cumple_plazo_de"]],
                                             _fecha(a.get("fecha") or a.get("emision")), usuario)

        glosas = _glosas(conn, expediente, datos.get("glosas", []), claves, usuario)
        for p in datos.get("pagos", []):
            if not conn.execute("select 1 from pago where expediente_id = %s and fecha = %s",
                                (expediente, _fecha(p["fecha"]))).fetchone():
                pid = conn.execute(
                    "insert into pago (expediente_id, fecha, impuesto, intereses, recargos, remision) "
                    "values (%s, %s, %s, %s, %s, %s) returning id",
                    (expediente, _fecha(p["fecha"]), p.get("impuesto"), p.get("intereses"), p.get("recargos"),
                     p.get("remision"))).fetchone()[0]
                cronologia.bitacora(conn, "pago", pid, None, None, p.get("impuesto"), usuario)
        if datos.get("estado"):
            conn.execute("update expediente set estado = %s where id = %s", (datos["estado"], expediente))
    return {"expediente_id": expediente, "actos_nuevos": nuevos, "glosas_nuevas": glosas}


def _glosas(conn, expediente: int, glosas: list[dict], claves: dict[str, int], usuario: str) -> int:
    """Glosas con su valor en cada acto: {"valores": {"borrador": 123.45, "final": 100.00}} (claves de actos)."""
    nuevas = 0
    for g in glosas:
        if conn.execute("select 1 from glosa where expediente_id = %s and seccion = %s and concepto = %s",
                        (expediente, g["seccion"], g["concepto"])).fetchone():
            continue
        gid = conn.execute(
            "insert into glosa (expediente_id, casilla, seccion, concepto, causal, base_legal, afecta) "
            "values (%s, %s, %s, %s, %s, %s, %s) returning id",
            (expediente, g.get("casilla"), g["seccion"], g["concepto"], g.get("causal"), g.get("base_legal"),
             g["afecta"])).fetchone()[0]
        for clave, monto in g.get("valores", {}).items():
            ref = g.get("referencias", {}).get(clave, {})
            conn.execute("insert into glosa_valor (glosa_id, acto_id, monto, cuadro, pagina) values (%s, %s, %s, %s, %s)",
                         (gid, claves[clave], monto, ref.get("cuadro"), ref.get("pagina")))
        if g.get("postura"):
            conn.execute("insert into decision (glosa_id, postura, fundamento, decidido_por) values (%s, %s, %s, %s)",
                         (gid, g["postura"], g.get("fundamento"), usuario))
        nuevas += 1
    return nuevas
