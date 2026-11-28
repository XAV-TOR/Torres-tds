"""Panel por patrocinado: sus expedientes, sus alertas de temporalidad y los pendientes que nadie vigila.

Las alertas se calculan siempre desde los datos (plazos, ítems, tareas, declaraciones y reglas de plazo);
ninguna fecha límite está escrita en el código.
"""

from __future__ import annotations

from datetime import date

from ..plazos.calendario import dias_habiles_restantes
from ..procesos.cronologia import Calendarios, bitacora, cliente_por_ruc

ROJO, AMBAR, INFO = "ROJO", "AMBAR", "INFO"
CERRADOS = ("PAGADO", "GANADO", "CERRADO", "ARCHIVADO")


def _sumar_anios(d: date, anios: int) -> date:
    try:
        return d.replace(year=d.year + anios)
    except ValueError:                                    # 29 de febrero
        return d.replace(year=d.year + anios, day=28)


def _regla(conn, codigo: str) -> tuple[int, str, str]:
    fila = conn.execute("select cantidad, unidad, base_legal from regla_plazo where codigo = %s", (codigo,)).fetchone()
    if not fila:
        raise ValueError(f"falta la regla de plazo {codigo}")
    return fila


def caducidades(conn, cliente_id: int, hoy: date) -> list[dict]:
    """Por cada declaración: hasta cuándo puede el SRI determinar y si ya hay orden que la interrumpió."""
    anios, unidad, base = _regla(conn, "CADUCIDAD_DECLARADO")
    if unidad != "ANIOS":
        raise ValueError("la regla CADUCIDAD_DECLARADO debe estar en años")
    filas = conn.execute(
        """select d.impuesto, d.ejercicio, d.tipo, d.serial, d.fecha_presentacion,
                  (select e.id from expediente e where e.cliente_id = d.cliente_id and e.ejercicio = d.ejercicio
                     and e.impuesto = d.impuesto order by e.id limit 1)
           from declaracion d where d.cliente_id = %s order by d.ejercicio desc, d.fecha_presentacion desc""",
        (cliente_id,)).fetchall()
    vistos, salida = set(), []
    for impuesto, ejercicio, tipo, serial, presentada, expediente in filas:
        if (impuesto, ejercicio) in vistos:              # cuenta la última declaración presentada del ejercicio
            continue
        vistos.add((impuesto, ejercicio))
        caduca = _sumar_anios(presentada, anios)
        salida.append({"impuesto": impuesto, "ejercicio": ejercicio, "tipo": tipo, "serial": serial,
                       "presentada": presentada, "caduca": caduca, "base_legal": base, "expediente_id": expediente,
                       "estado": "INTERRUMPIDA" if expediente else ("CADUCADA" if caduca < hoy else "ABIERTA")})
    return salida


def alertas(conn, hoy: date | None = None, cliente_id: int | None = None) -> list[dict]:
    hoy = hoy or date.today()
    libres = Calendarios(conn)
    filtro, args = ("and c.id = %s", (cliente_id,)) if cliente_id else ("", ())
    salida: list[dict] = []

    for cid, razon, eid, ejercicio, impuesto, etapa, numero, venc, canton in conn.execute(
            f"""select c.id, c.razon_social, e.id, e.ejercicio, e.impuesto, a.etapa, coalesce(a.numero, a.tramite),
                       p.vencimiento, coalesce(p.canton, e.canton)
                from plazo p join acto a on a.id = p.acto_id join expediente e on e.id = a.expediente_id
                join cliente c on c.id = e.cliente_id
                where p.cumplido_en is null and e.estado not in {CERRADOS} {filtro}
                  and not exists (select 1 from plazo q where q.ampliacion_de = p.id)""", args).fetchall():
        if venc < hoy:
            nivel, texto, dias = ROJO, f"Plazo vencido el {venc:%d-%m-%Y} sin registrar cumplimiento", None
        else:
            dias = dias_habiles_restantes(hoy, venc, libres(canton))
            nivel = ROJO if dias <= 3 else AMBAR if dias <= 10 else INFO
            texto = f"Vence el {venc:%d-%m-%Y}: quedan {dias} días hábiles"
        salida.append(_alerta(cid, razon, eid, f"{impuesto} {ejercicio}", "PLAZO", nivel,
                              f"{etapa.title()} {numero or ''}: {texto}".replace("  ", " "), venc, dias))

    for cid, razon, eid, ejercicio, impuesto, pendientes in conn.execute(
            f"""select c.id, c.razon_social, e.id, e.ejercicio, e.impuesto, count(*)
                from requerimiento_item i join acto a on a.id = i.acto_id join expediente e on e.id = a.expediente_id
                join cliente c on c.id = e.cliente_id
                where i.estado in ('POR_VERIFICAR', 'PENDIENTE', 'PARCIAL') and e.estado not in {CERRADOS} {filtro}
                group by 1, 2, 3, 4, 5""", args).fetchall():
        salida.append(_alerta(cid, razon, eid, f"{impuesto} {ejercicio}", "ITEMS", AMBAR,
                              f"{pendientes} ítems de requerimientos sin confirmar su entrega", None, None))

    for cid, razon, eid, ejercicio, impuesto, descripcion, vence, creado in conn.execute(
            f"""select c.id, c.razon_social, e.id, e.ejercicio, e.impuesto, t.descripcion, t.vence, t.creado_en::date
                from tarea t join expediente e on e.id = t.expediente_id join cliente c on c.id = e.cliente_id
                where t.hecha_en is null {filtro}""", args).fetchall():
        nivel = ROJO if vence and vence < hoy else AMBAR if vence else INFO
        salida.append(_alerta(cid, razon, eid, f"{impuesto} {ejercicio}", "PENDIENTE", nivel, descripcion, vence, None))

    clientes = [cliente_id] if cliente_id else [c for (c,) in conn.execute("select id from cliente").fetchall()]
    for cid in clientes:
        razon = conn.execute("select razon_social from cliente where id = %s", (cid,)).fetchone()[0]
        for c in caducidades(conn, cid, hoy):
            if c["estado"] != "ABIERTA":
                continue
            meses = (c["caduca"].year - hoy.year) * 12 + c["caduca"].month - hoy.month
            nivel = AMBAR if meses <= 6 else INFO
            salida.append(_alerta(cid, razon, None, f"{c['impuesto']} {c['ejercicio']}", "CADUCIDAD", nivel,
                                  f"El SRI puede determinar este ejercicio hasta el {c['caduca']:%d-%m-%Y} "
                                  f"({c['base_legal']})", c["caduca"], None))

        # Ejercicios ya declarados que todavía no están cargados: sin su fecha no se puede vigilar la caducidad.
        ultimo = conn.execute("select max(ejercicio) from declaracion where cliente_id = %s and impuesto = %s",
                              (cid, "Impuesto a la Renta")).fetchone()[0]
        if ultimo:
            for anio in range(ultimo + 1, hoy.year if hoy.month >= 5 else hoy.year - 1):
                salida.append(_alerta(cid, razon, None, f"Impuesto a la Renta {anio}", "DECLARACION", INFO,
                                      "Falta cargar la declaración: sin su fecha no se puede vigilar la caducidad",
                                      None, None))

    orden = {ROJO: 0, AMBAR: 1, INFO: 2}
    return sorted(salida, key=lambda a: (orden[a["nivel"]], a["fecha"] or date.max))


def _alerta(cliente_id, razon, expediente_id, caso, tipo, nivel, mensaje, fecha, dias) -> dict:
    return {"cliente_id": cliente_id, "razon_social": razon, "expediente_id": expediente_id, "caso": caso, "tipo": tipo,
            "nivel": nivel, "mensaje": mensaje, "fecha": fecha, "dias_habiles": dias}


def patrocinados(conn, hoy: date | None = None) -> list[dict]:
    todas = alertas(conn, hoy)
    filas = conn.execute(
        f"""select c.id, c.ruc, c.razon_social, count(e.id),
                   count(e.id) filter (where e.estado not in {CERRADOS})
            from cliente c left join expediente e on e.cliente_id = c.id
            group by c.id order by c.razon_social""").fetchall()
    return [{"id": i, "ruc": ruc, "razon_social": r, "expedientes": n, "abiertos": a,
             "rojas": sum(1 for x in todas if x["cliente_id"] == i and x["nivel"] == ROJO),
             "ambar": sum(1 for x in todas if x["cliente_id"] == i and x["nivel"] == AMBAR)}
            for i, ruc, r, n, a in filas]


def ficha(conn, cliente_id: int, hoy: date | None = None) -> dict | None:
    hoy = hoy or date.today()
    c = conn.execute("select id, ruc, razon_social from cliente where id = %s", (cliente_id,)).fetchone()
    if not c:
        return None
    expedientes = []
    for eid, impuesto, ejercicio, administracion, estado in conn.execute(
            "select id, impuesto, ejercicio, administracion, estado from expediente where cliente_id = %s "
            "order by ejercicio desc, id desc", (cliente_id,)).fetchall():
        ultimo = conn.execute(
            """select a.etapa, et.nombre, coalesce(a.numero, a.tramite), a.asunto,
                      coalesce(a.fecha_notificacion, a.fecha_emision)
               from acto a join etapa et on et.codigo = a.etapa where a.expediente_id = %s
               order by coalesce(a.fecha_notificacion, a.fecha_emision) desc nulls last, a.id desc limit 1""",
            (eid,)).fetchone()
        glosado = conn.execute(
            "select sum(valor_final) from glosa_estado where expediente_id = %s and afecta = 'CONCILIACION'",
            (eid,)).fetchone()[0]
        expedientes.append({"id": eid, "impuesto": impuesto, "ejercicio": ejercicio, "administracion": administracion,
                            "estado": estado, "glosado_final": glosado,
                            "ultimo": dict(zip(("etapa", "tipo", "numero", "asunto", "fecha"), ultimo)) if ultimo else None})
    representantes = [dict(zip(("nombre", "identificacion", "desde", "hasta"), f)) for f in conn.execute(
        "select nombre, identificacion, desde, hasta from representante where cliente_id = %s order by desde nulls first",
        (cliente_id,)).fetchall()]
    contrapartes = [dict(zip(("nombre", "relacion", "fuente"), f)) for f in conn.execute(
        "select nombre, relacion, fuente from contraparte where cliente_id = %s order by nombre", (cliente_id,)).fetchall()]
    return {"id": c[0], "ruc": c[1], "razon_social": c[2], "expedientes": expedientes,
            "representantes": representantes, "contrapartes": contrapartes,
            "caducidades": caducidades(conn, cliente_id, hoy), "alertas": alertas(conn, hoy, cliente_id)}


def importar_ficha(conn, datos: dict, usuario: str) -> dict:
    """Declaraciones, contrapartes y pendientes de un patrocinado (idempotente).

    {"cliente": {"ruc", "razon_social"}, "declaraciones": [{"impuesto", "ejercicio", "tipo", "serial",
     "fecha_presentacion", "fuente"}], "contrapartes": [{"nombre", "identificacion", "relacion", "fuente"}],
     "tareas": [{"impuesto", "ejercicio", "descripcion", "vence", "responsable", "origen"}]}
    """
    c = datos["cliente"]
    nuevos = {"declaraciones": 0, "contrapartes": 0, "tareas": 0}
    with conn.transaction():
        cid = cliente_por_ruc(conn, c["ruc"], c["razon_social"], usuario)
        for d in datos.get("declaraciones", []):
            r = conn.execute(
                """insert into declaracion (cliente_id, impuesto, ejercicio, tipo, serial, fecha_presentacion, fuente)
                   values (%s, %s, %s, %s, %s, %s, %s) on conflict do nothing returning id""",
                (cid, d["impuesto"], d["ejercicio"], d.get("tipo", "ORIGINAL"), d.get("serial"),
                 date.fromisoformat(d["fecha_presentacion"]), d.get("fuente"))).fetchone()
            if r:
                bitacora(conn, "declaracion", r[0], None, None, f"{d['impuesto']} {d['ejercicio']}", usuario)
                nuevos["declaraciones"] += 1
        for k in datos.get("contrapartes", []):
            r = conn.execute(
                """insert into contraparte (cliente_id, nombre, identificacion, relacion, fuente)
                   values (%s, %s, %s, %s, %s) on conflict do nothing returning id""",
                (cid, k["nombre"], k.get("identificacion"), k["relacion"], k.get("fuente"))).fetchone()
            if r:
                bitacora(conn, "contraparte", r[0], None, None, k["nombre"], usuario)
                nuevos["contrapartes"] += 1
        for t in datos.get("tareas", []):
            e = conn.execute("select id from expediente where cliente_id = %s and impuesto = %s and ejercicio = %s "
                             "order by id limit 1", (cid, t["impuesto"], t["ejercicio"])).fetchone()
            if not e:
                raise ValueError(f"no hay expediente {t['impuesto']} {t['ejercicio']} para la tarea")
            if conn.execute("select 1 from tarea where expediente_id = %s and descripcion = %s",
                            (e[0], t["descripcion"])).fetchone():
                continue
            tid = conn.execute(
                "insert into tarea (expediente_id, descripcion, responsable, vence, origen) values (%s, %s, %s, %s, %s) "
                "returning id", (e[0], t["descripcion"], t.get("responsable"),
                                 date.fromisoformat(t["vence"]) if t.get("vence") else None, t.get("origen"))).fetchone()[0]
            bitacora(conn, "tarea", tid, None, None, t["descripcion"], usuario)
            nuevos["tareas"] += 1
    return {"cliente_id": cid, **nuevos}


def conflictos(conn, nombre: str) -> list[dict]:
    """¿Este nombre o RUC es contraparte de algún patrocinado? Se consulta antes de aceptar un cliente nuevo."""
    patron = f"%{nombre.strip()}%"
    return [dict(zip(("patrocinado", "contraparte", "relacion"), f)) for f in conn.execute(
        """select c.razon_social, k.nombre, k.relacion from contraparte k join cliente c on c.id = k.cliente_id
           where k.nombre ilike %s or k.identificacion = %s""", (patron, nombre.strip())).fetchall()]
