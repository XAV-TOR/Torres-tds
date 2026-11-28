"""Feriados locales: cada plazo descuenta los del cantón de su expediente, y el criterio es un dato."""

import io
from datetime import date

from torres_tds.api.migrar import migrar
from torres_tds.patrocinados import panel
from torres_tds.plazos.recalcular import recalcular
from torres_tds.procesos import cronologia


def _expediente(conn, canton=None):
    eid = cronologia.abrir_expediente(conn, ruc="0190000000001", razon_social="PRUEBA S.A.", impuesto="Impuesto a la Renta",
                                      ejercicio=2024, administracion="SRI", orden_numero="ORD-1", orden_emision=date(2026, 3, 2),
                                      orden_notificacion=date(2026, 3, 2), usuario="xt")
    if canton:
        cronologia.fijar_canton(conn, eid, canton, "xt")
    return eid


def test_feriado_de_cuenca_corre_el_plazo_solo_en_cuenca(conn):
    migrar(conn, salida=io.StringIO())
    # notificado el jueves 9-abr-2026; 3 días hábiles: 10, (13 es feriado en Cuenca), 14, 15
    cuenca = _expediente(conn, "Cuenca")
    a = cronologia.registrar_acto(conn, expediente_id=cuenca, etapa="REQUERIMIENTO", numero="R1",
                                  fecha_notificacion=date(2026, 4, 9), plazo_dias=3, usuario="xt")
    venc = conn.execute("select vencimiento from plazo where acto_id = %s", (a,)).fetchone()[0]
    assert venc == date(2026, 4, 15)
    assert cronologia.feriados(conn, "GUAYAQUIL") >= {date(2026, 7, 24)}
    assert date(2026, 4, 13) not in cronologia.feriados(conn, "QUITO")

    # sin cantón cuenta como día hábil; al fijar el cantón se recalcula y queda en la bitácora
    otro = cronologia.abrir_expediente(conn, ruc="0190000000002", razon_social="OTRA S.A.", impuesto="IVA", ejercicio=2024,
                                       administracion="SRI", orden_numero="ORD-2", orden_emision=date(2026, 3, 2),
                                       orden_notificacion=date(2026, 3, 2), usuario="xt")
    b = cronologia.registrar_acto(conn, expediente_id=otro, etapa="REQUERIMIENTO", numero="R2",
                                  fecha_notificacion=date(2026, 4, 9), plazo_dias=3, usuario="xt")
    assert conn.execute("select vencimiento from plazo where acto_id = %s", (b,)).fetchone()[0] == date(2026, 4, 14)
    cronologia.fijar_canton(conn, otro, "cuenca", "xt")
    assert len(recalcular(conn)) == 1
    assert conn.execute("select vencimiento from plazo where acto_id = %s", (b,)).fetchone()[0] == date(2026, 4, 15)

    # el criterio jurídico es un dato: si se desactiva, el feriado local deja de contar
    conn.execute("update criterio set valor = false where codigo = 'FERIADOS_LOCALES_SUSPENDEN_PLAZOS'")
    assert date(2026, 4, 13) not in cronologia.feriados(conn, "CUENCA")
    assert len(recalcular(conn)) == 2
    assert panel.alertas(conn, hoy=date(2026, 4, 10))     # el panel sigue calculando con el calendario de cada cantón


def test_actualizar_hoy_propone_y_el_abogado_confirma(conn):
    from torres_tds.plazos import actualizar_feriados as af
    migrar(conn, salida=io.StringIO())
    assert af.trasladar(date(2023, 4, 12)) == date(2023, 4, 14)       # miércoles → viernes
    assert af.trasladar(date(2023, 7, 25)) == date(2023, 7, 24)       # martes → lunes
    assert af.trasladar(date(2025, 12, 6)) == date(2025, 12, 5)       # sábado → viernes
    assert af.trasladar(date(2026, 12, 6)) == date(2026, 12, 7)       # domingo → lunes
    _expediente(conn, "Cuenca")
    loja = cronologia.abrir_expediente(conn, ruc="1190000000001", razon_social="LOJANA S.A.", impuesto="IVA", ejercicio=2025,
                                       administracion="SRI", orden_numero="ORD-9", orden_emision=date(2026, 3, 2),
                                       orden_notificacion=date(2026, 3, 2), usuario="xt")
    cronologia.fijar_canton(conn, loja, "Loja", "xt")
    r = af.actualizar(conn, "xt", hoy=date(2026, 11, 27), consultar_internet=False)
    assert r["cantones"] == ["CUENCA", "LOJA"]
    assert [(n["fecha"], n["ambito"]) for n in r["nuevas"]] == [(date(2027, 4, 12), "CUENCA")]   # 2026 ya estaba
    assert "LOJA" in r["avisos"][0]
    assert af.actualizar(conn, "xt", hoy=date(2026, 11, 27), consultar_internet=False)["nuevas"] == []   # no repite
    pid = conn.execute("select id from feriado_propuesto").fetchone()[0]
    af.resolver(conn, pid, True, "xt")
    assert date(2027, 4, 12) in cronologia.feriados(conn, "CUENCA")
