"""Expediente desde la orden de determinación: actos, plazos, requerimientos con sus ítems y bitácora.

Toda modificación de un ítem o de un plazo queda en `registro_cambio` (regla 2 del proyecto).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from ..plazos import calendario

ESTADOS_ITEM = ("POR_VERIFICAR", "PENDIENTE", "PARCIAL", "ENTREGADO", "NO_DISPONIBLE")


def feriados(conn, canton: str | None = None) -> set[date]:
    """Días no hábiles: los feriados nacionales y, si el criterio vigente lo dice, los del cantón indicado."""
    if canton:
        locales = conn.execute("select valor from criterio where codigo = 'FERIADOS_LOCALES_SUSPENDEN_PLAZOS'").fetchone()
        if locales and locales[0]:
            return {f for (f,) in conn.execute("select fecha from feriado where ambito in ('NACIONAL', %s)",
                                               (canton.upper(),)).fetchall()}
    return {f for (f,) in conn.execute("select fecha from feriado where ambito = 'NACIONAL'").fetchall()}


def canton_expediente(conn, expediente_id: int) -> str | None:
    fila = conn.execute("select canton from expediente where id = %s", (expediente_id,)).fetchone()
    return fila[0] if fila else None


def canton_acto(conn, acto_id: int) -> str | None:
    fila = conn.execute("select e.canton from acto a join expediente e on e.id = a.expediente_id where a.id = %s",
                        (acto_id,)).fetchone()
    return fila[0] if fila else None


def canton_plazo(conn, plazo_id: int) -> str | None:
    fila = conn.execute("select coalesce(p.canton, e.canton) from plazo p join acto a on a.id = p.acto_id "
                        "join expediente e on e.id = a.expediente_id where p.id = %s", (plazo_id,)).fetchone()
    return fila[0] if fila else None


def fijar_canton(conn, expediente_id: int, canton: str | None, usuario: str) -> None:
    """Cantón de la autoridad o tribunal del expediente; sus plazos se recalculan con los feriados de ese cantón."""
    canton = canton.strip().upper() if canton else None
    anterior = canton_expediente(conn, expediente_id)
    if anterior != canton:
        conn.execute("update expediente set canton = %s where id = %s", (canton, expediente_id))
        bitacora(conn, "expediente", expediente_id, "canton", anterior, canton, usuario)


class Calendarios:
    """Cache de feriados por cantón para no consultar la base en cada plazo."""

    def __init__(self, conn):
        self.conn, self._cache = conn, {}

    def __call__(self, canton: str | None) -> set[date]:
        clave = (canton or "").upper()
        if clave not in self._cache:
            self._cache[clave] = feriados(self.conn, canton)
        return self._cache[clave]


def bitacora(conn, tabla: str, registro_id: int, campo: str | None, anterior, nuevo, usuario: str) -> None:
    conn.execute("insert into registro_cambio (tabla, registro_id, campo, valor_anterior, valor_nuevo, usuario) "
                 "values (%s, %s, %s, %s, %s, %s)",
                 (tabla, registro_id, campo, None if anterior is None else str(anterior),
                  None if nuevo is None else str(nuevo), usuario))


def cliente_por_ruc(conn, ruc: str, razon_social: str, usuario: str) -> int:
    fila = conn.execute("select id from cliente where ruc = %s", (ruc,)).fetchone()
    if fila:
        return fila[0]
    cid = conn.execute("insert into cliente (ruc, razon_social) values (%s, %s) returning id",
                       (ruc, razon_social)).fetchone()[0]
    bitacora(conn, "cliente", cid, None, None, razon_social, usuario)
    return cid


def abrir_expediente(conn, *, ruc: str, razon_social: str, impuesto: str, ejercicio: int, administracion: str | None,
                     orden_numero: str, orden_emision: date | None, orden_notificacion: date | None,
                     auditor_responsable: str | None = None, auditor_alterno: str | None = None,
                     contador_ejercicio: str | None = None, contador_actual: str | None = None,
                     usuario: str) -> int:
    """Abre el expediente con su orden de determinación como primer acto."""
    with conn.transaction():
        cliente = cliente_por_ruc(conn, ruc, razon_social, usuario)
        existe = conn.execute(
            "select e.id from expediente e join acto a on a.expediente_id = e.id "
            "where a.etapa = 'ORDEN' and a.numero = %s", (orden_numero,)).fetchone()
        if existe:
            return existe[0]
        exp = conn.execute(
            """insert into expediente (cliente_id, impuesto, ejercicio, administracion, via_procesal, estado,
               auditor_responsable, auditor_alterno, contador_ejercicio, contador_actual)
               values (%s, %s, %s, %s, 'determinación', 'ABIERTO', %s, %s, %s, %s) returning id""",
            (cliente, impuesto, ejercicio, administracion, auditor_responsable, auditor_alterno,
             contador_ejercicio, contador_actual)).fetchone()[0]
        bitacora(conn, "expediente", exp, None, None, f"abierto por orden {orden_numero}", usuario)
        registrar_acto(conn, expediente_id=exp, etapa="ORDEN", numero=orden_numero, asunto="Orden de determinación",
                       fecha_emision=orden_emision, fecha_notificacion=orden_notificacion, usuario=usuario)
    return exp


def registrar_acto(conn, *, expediente_id: int, etapa: str, numero: str | None, usuario: str,
                   asunto: str | None = None, origen: str = "SRI", tramite: str | None = None,
                   firmado_por: str | None = None, responde_a: int | None = None,
                   fecha_emision: date | None = None, fecha_notificacion: date | None = None,
                   plazo_dias: int | None = None, plazo_fuente: str | None = None,
                   amplia_plazo_de: int | None = None, responsable: str | None = None) -> int:
    """Registra un acto o escrito. Con `plazo_dias` calcula su vencimiento en días hábiles desde la notificación.

    Con `amplia_plazo_de` (id del plazo original) el plazo es una ampliación: se valida contra el art. 161 COA.
    """
    acto = conn.execute(
        """insert into acto (expediente_id, etapa, numero, asunto, origen, tramite, firmado_por, responde_a,
           fecha_emision, fecha_notificacion) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
        (expediente_id, etapa, numero, asunto, origen, tramite, firmado_por, responde_a, fecha_emision,
         fecha_notificacion)).fetchone()[0]
    bitacora(conn, "acto", acto, None, None, f"{etapa} {numero or tramite or ''}".strip(), usuario)
    if plazo_dias:
        if fecha_notificacion is None:
            raise ValueError("para calcular el plazo hace falta la fecha de notificación")
        if amplia_plazo_de is not None:
            original = conn.execute("select dias_habiles, vencimiento from plazo where id = %s",
                                    (amplia_plazo_de,)).fetchone()
            if not original:
                raise ValueError("plazo original no encontrado")
            control = calendario.controlar_ampliacion(original[0], plazo_dias, None, original[1])
            if not control.procede:
                raise ValueError(f"ampliación improcedente: {control.motivo}")
        venc = calendario.vencimiento(fecha_notificacion, plazo_dias, feriados(conn, canton_expediente(conn, expediente_id)))
        pid = conn.execute(
            """insert into plazo (acto_id, tipo, dias_habiles, inicio, vencimiento, responsable, ampliacion_de, fuente)
               values (%s, %s, %s, %s, %s, %s, %s, %s) returning id""",
            (acto, "ampliación" if amplia_plazo_de else etapa.lower(), plazo_dias, fecha_notificacion, venc,
             responsable, amplia_plazo_de, plazo_fuente)).fetchone()[0]
        bitacora(conn, "plazo", pid, "vencimiento", None, venc, usuario)
    return acto


def completar_acto(conn, acto_id: int, *, usuario: str, fecha_notificacion: date | None = None,
                   plazo_dias: int | None = None, plazo_fuente: str | None = None) -> bool:
    """Completa un acto ya registrado con datos que llegaron después (la fecha de notificación o su plazo).

    Nunca sobrescribe: solo llena lo que estaba vacío, y cada dato nuevo queda en la bitácora.
    """
    cambio = False
    actual = conn.execute("select fecha_notificacion from acto where id = %s", (acto_id,)).fetchone()[0]
    if fecha_notificacion and actual is None:
        conn.execute("update acto set fecha_notificacion = %s where id = %s", (fecha_notificacion, acto_id))
        bitacora(conn, "acto", acto_id, "fecha_notificacion", None, fecha_notificacion, usuario)
        actual, cambio = fecha_notificacion, True
    if plazo_dias and actual and not conn.execute("select 1 from plazo where acto_id = %s", (acto_id,)).fetchone():
        etapa = conn.execute("select etapa from acto where id = %s", (acto_id,)).fetchone()[0]
        venc = calendario.vencimiento(actual, plazo_dias, feriados(conn, canton_acto(conn, acto_id)))
        pid = conn.execute(
            "insert into plazo (acto_id, tipo, dias_habiles, inicio, vencimiento, fuente) values (%s, %s, %s, %s, %s, %s) "
            "returning id", (acto_id, etapa.lower(), plazo_dias, actual, venc, plazo_fuente)).fetchone()[0]
        bitacora(conn, "plazo", pid, "vencimiento", None, venc, usuario)
        cambio = True
    return cambio


def cumplir_plazo(conn, plazo_id: int, fecha: date, usuario: str) -> None:
    anterior = conn.execute("select cumplido_en from plazo where id = %s", (plazo_id,)).fetchone()
    if anterior is None:
        raise ValueError("plazo no encontrado")
    conn.execute("update plazo set cumplido_en = %s where id = %s", (fecha, plazo_id))
    bitacora(conn, "plazo", plazo_id, "cumplido_en", anterior[0], fecha, usuario)


def agregar_items(conn, requerimiento_id: int, items: list[dict], usuario: str) -> list[int]:
    ids = []
    for it in items:
        iid = conn.execute(
            """insert into requerimiento_item (acto_id, numero, descripcion, casilla, monto_referencia, responsable)
               values (%s, %s, %s, %s, %s, %s) on conflict (acto_id, numero) do nothing returning id""",
            (requerimiento_id, it["numero"], it["descripcion"], it.get("casilla"),
             Decimal(str(it["monto_referencia"])) if it.get("monto_referencia") is not None else None,
             it.get("responsable"))).fetchone()
        if iid:
            ids.append(iid[0])
            bitacora(conn, "requerimiento_item", iid[0], None, None, it["numero"], usuario)
    return ids


def actualizar_item(conn, item_id: int, cambios: dict, usuario: str) -> None:
    permitidos = ("estado", "entregado_en", "responsable", "observacion")
    actual = conn.execute(f"select {', '.join(permitidos)} from requerimiento_item where id = %s",
                          (item_id,)).fetchone()
    if actual is None:
        raise ValueError("ítem no encontrado")
    if "estado" in cambios and cambios["estado"] not in ESTADOS_ITEM:
        raise ValueError(f"estado inválido: {cambios['estado']}")
    with conn.transaction():
        for campo, anterior in zip(permitidos, actual):
            if campo in cambios and cambios[campo] != anterior:
                conn.execute(f"update requerimiento_item set {campo} = %s where id = %s", (cambios[campo], item_id))
                bitacora(conn, "requerimiento_item", item_id, campo, anterior, cambios[campo], usuario)


def cronologia(conn, expediente_id: int, hoy: date | None = None) -> list[dict]:
    hoy = hoy or date.today()
    libres = Calendarios(conn)
    filas = conn.execute(
        """select acto_id, etapa, tipo, numero, asunto, origen, tramite, firmado_por, fecha_emision, fecha_notificacion,
                  responde_a, plazo_id, dias_habiles, vencimiento, cumplido_en, ampliacion_de, estado_plazo
           from cronologia where expediente_id = %s""", (expediente_id,)).fetchall()
    claves = ("acto_id", "etapa", "tipo", "numero", "asunto", "origen", "tramite", "firmado_por", "fecha_emision",
              "fecha_notificacion", "responde_a", "plazo_id", "dias_habiles", "vencimiento", "cumplido_en",
              "ampliacion_de", "estado_plazo")
    salida = []
    for f in filas:
        d = dict(zip(claves, f))
        if d["vencimiento"] and d["estado_plazo"] == "EN_CURSO":
            d["dias_restantes"] = calendario.dias_habiles_restantes(hoy, d["vencimiento"],
                                                                    libres(canton_plazo(conn, d["plazo_id"])))
        salida.append(d)
    return salida


def items(conn, expediente_id: int) -> list[dict]:
    filas = conn.execute(
        """select i.id, i.acto_id, a.numero, i.numero, i.descripcion, i.casilla, i.monto_referencia, i.estado,
                  i.entregado_en, e.tramite, i.responsable, i.observacion
           from requerimiento_item i join acto a on a.id = i.acto_id
           left join acto e on e.id = i.entregado_en
           where a.expediente_id = %s
           order by a.id, string_to_array(i.numero, '.')::int[]""", (expediente_id,)).fetchall()
    claves = ("id", "requerimiento_id", "requerimiento", "numero", "descripcion", "casilla", "monto_referencia",
              "estado", "entregado_en", "tramite_entrega", "responsable", "observacion")
    return [dict(zip(claves, f)) for f in filas]


def historial(conn, expediente_id: int) -> list[dict]:
    """Bitácora del expediente: cambios en el expediente, sus actos, plazos e ítems."""
    filas = conn.execute(
        """select r.cambiado_en, r.usuario, r.tabla, r.registro_id, r.campo, r.valor_anterior, r.valor_nuevo
           from registro_cambio r
           where (r.tabla = 'expediente' and r.registro_id = %(e)s)
              or (r.tabla = 'acto' and r.registro_id in (select id from acto where expediente_id = %(e)s))
              or (r.tabla = 'plazo' and r.registro_id in
                    (select p.id from plazo p join acto a on a.id = p.acto_id where a.expediente_id = %(e)s))
              or (r.tabla = 'requerimiento_item' and r.registro_id in
                    (select i.id from requerimiento_item i join acto a on a.id = i.acto_id where a.expediente_id = %(e)s))
           order by r.cambiado_en desc, r.id desc""", {"e": expediente_id}).fetchall()
    claves = ("cuando", "usuario", "tabla", "registro_id", "campo", "anterior", "nuevo")
    return [dict(zip(claves, f)) for f in filas]
