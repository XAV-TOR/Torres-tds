"""«Actualizar hoy»: busca los feriados que faltan para los cantones de las causas abiertas y los propone.

Nada entra solo al calendario: cada propuesta la acepta o la rechaza un abogado, y al aceptarla se recalculan los
plazos con bitácora. Fuentes:

- REGLA: el aniversario fijo de cada cantón (tabla `canton_aniversario`) trasladado según la Ley de Feriados:
  sábado → viernes anterior, domingo → lunes siguiente, martes → lunes anterior, miércoles o jueves → viernes.
- NAGER: calendario público date.nager.at, solo para cruzar los nacionales. No trae los días por decreto ni los
  locales, así que un decreto se carga a mano con su fuente.
"""

from __future__ import annotations

import json
import urllib.request
from datetime import date, timedelta

from ..procesos.cronologia import bitacora

NAGER = "https://date.nager.at/api/v3/PublicHolidays/{anio}/EC"
CERRADOS = ("PAGADO", "GANADO", "CERRADO", "ARCHIVADO")


def trasladar(dia: date) -> date:
    """Fecha de descanso según la Ley de Feriados (se exceptúan 1-ene, 25-dic y carnaval, que no son cantonales)."""
    return {5: dia - timedelta(days=1),          # sábado → viernes
            6: dia + timedelta(days=1),          # domingo → lunes
            1: dia - timedelta(days=1),          # martes → lunes
            2: dia + timedelta(days=2),          # miércoles → viernes
            3: dia + timedelta(days=1)}.get(dia.weekday(), dia)   # jueves → viernes; lunes y viernes quedan


def _nacionales_publicos(anio: int) -> list[tuple[date, str]]:
    req = urllib.request.Request(NAGER.format(anio=anio), headers={"User-Agent": "TorresTDS/0.1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return [(date.fromisoformat(h["date"]), h["localName"]) for h in json.load(r)]


def actualizar(conn, usuario: str, hoy: date | None = None, consultar_internet: bool = True) -> dict:
    hoy = hoy or date.today()
    anios = (hoy.year, hoy.year + 1)
    cantones = [c for (c,) in conn.execute(
        f"select distinct canton from expediente where canton is not null and estado not in {CERRADOS} order by 1")]
    cargados = set(conn.execute("select fecha, ambito from feriado").fetchall())
    ya_propuestos = set(conn.execute("select fecha, ambito from feriado_propuesto").fetchall())
    nuevas, avisos = [], []

    def proponer(fecha: date, ambito: str, descripcion: str, origen: str, fuente: str) -> None:
        if (fecha, ambito) in cargados or (fecha, ambito) in ya_propuestos:
            return
        conn.execute("insert into feriado_propuesto (fecha, ambito, descripcion, origen, fuente) values (%s, %s, %s, %s, %s)",
                     (fecha, ambito, descripcion, origen, fuente))
        ya_propuestos.add((fecha, ambito))
        nuevas.append({"fecha": fecha, "ambito": ambito, "descripcion": descripcion, "origen": origen})

    sin_aniversario = []
    for canton in cantones:
        filas = conn.execute("select mes, dia, motivo from canton_aniversario where canton = %s", (canton,)).fetchall()
        if not filas:
            sin_aniversario.append(canton)
        for mes, dia, motivo in filas:
            for anio in anios:
                original = date(anio, mes, dia)
                efectiva = trasladar(original)
                texto = motivo if efectiva == original else f"{motivo} ({original:%d-%m} trasladado)"
                proponer(efectiva, canton, texto, "REGLA", "Ley de Feriados: confirmar con el calendario oficial del año")
    if sin_aniversario:
        avisos.append(f"Sin aniversario cargado para: {', '.join(sin_aniversario)}; agrégalo para que se proponga solo")

    if consultar_internet:
        for anio in anios:
            try:
                publicos = _nacionales_publicos(anio)
            except Exception as e:                       # sin internet o servicio caído: se sigue con lo demás
                avisos.append(f"No se pudo consultar el calendario público de {anio}: {e}")
                continue
            nacionales = {f for (f, a) in cargados if a == "NACIONAL" and f.year == anio}
            for fecha, nombre in publicos:
                proponer(fecha, "NACIONAL", nombre, "NAGER", NAGER.format(anio=anio))
            faltan_alla = sorted(nacionales - {f for f, _ in publicos})
            if faltan_alla:
                avisos.append(f"{anio}: tenemos {len(faltan_alla)} feriados nacionales que el calendario público no trae "
                              f"(decretos o traslados): {', '.join(f'{d:%d-%m}' for d in faltan_alla)}")
    if nuevas:
        bitacora(conn, "feriado_propuesto", 0, None, None, f"{len(nuevas)} propuestas nuevas", usuario)
    return {"cantones": cantones, "anios": list(anios), "nuevas": nuevas, "avisos": avisos}


def resolver(conn, propuesta_id: int, aceptar: bool, usuario: str) -> int:
    """Acepta (entra al calendario y se recalculan los plazos) o rechaza una propuesta. Devuelve plazos recalculados."""
    from .recalcular import recalcular
    fila = conn.execute("select fecha, ambito, descripcion, origen, estado from feriado_propuesto where id = %s",
                        (propuesta_id,)).fetchone()
    if not fila or fila[4] != "PROPUESTO":
        raise ValueError("propuesta no encontrada o ya resuelta")
    fecha, ambito, descripcion, origen, _ = fila
    with conn.transaction():
        conn.execute("update feriado_propuesto set estado = %s, revisado_por = %s, revisado_en = now() where id = %s",
                     ("ACEPTADO" if aceptar else "RECHAZADO", usuario, propuesta_id))
        if not aceptar:
            return 0
        conn.execute("insert into feriado (fecha, ambito, descripcion) values (%s, %s, %s) on conflict do nothing",
                     (fecha, ambito, f"{descripcion} [{origen.lower()}, aceptado por {usuario}]"))
        bitacora(conn, "feriado", propuesta_id, ambito, None, f"{fecha} {descripcion}", usuario)
        return len(recalcular(conn))
