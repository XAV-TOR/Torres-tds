"""Plazos en días hábiles, verificados contra fechas reales de un proceso de determinación."""

from datetime import date

from torres_tds.plazos.calendario import controlar_ampliacion, dias_habiles_restantes, vencimiento

FERIADOS_2026 = {date(2026, 10, 9), date(2026, 11, 2), date(2026, 11, 3), date(2026, 12, 25)}


def test_requerimiento_12_dias_habiles():
    # requerimiento notificado el jueves 3-sep-2026 con 12 días hábiles: el SRI fijó el vencimiento el 21-sep-2026
    assert vencimiento(date(2026, 9, 3), 12, FERIADOS_2026) == date(2026, 9, 21)


def test_ampliacion_6_dias_desde_el_oficio():
    # oficio de ampliación notificado el 21-sep-2026 con 6 días hábiles: la entrega del 29-sep fue dentro de plazo
    assert vencimiento(date(2026, 9, 21), 6, FERIADOS_2026) == date(2026, 9, 29)


def test_feriados_no_cuentan():
    # jueves 29-oct + 3 días hábiles: 30-oct, (2 y 3 de noviembre son feriados) 4-nov, 5-nov
    assert vencimiento(date(2026, 10, 29), 3, FERIADOS_2026) == date(2026, 11, 5)
    # el viernes 9-oct (Independencia de Guayaquil) tampoco cuenta
    assert vencimiento(date(2026, 10, 7), 2, FERIADOS_2026) == date(2026, 10, 12)


def test_ampliacion_no_excede_la_mitad():
    assert controlar_ampliacion(12, 6, date(2026, 9, 21), date(2026, 9, 21)).procede
    no = controlar_ampliacion(12, 8, date(2026, 9, 21), date(2026, 9, 21))
    assert not no.procede and no.maximo == 6
    tarde = controlar_ampliacion(12, 6, date(2026, 9, 22), date(2026, 9, 21))
    assert not tarde.procede and "vencido" in tarde.motivo


def test_dias_restantes():
    assert dias_habiles_restantes(date(2026, 9, 25), date(2026, 9, 29), FERIADOS_2026) == 2
    assert dias_habiles_restantes(date(2026, 9, 29), date(2026, 9, 29), FERIADOS_2026) == 0
    assert dias_habiles_restantes(date(2026, 10, 1), date(2026, 9, 29), FERIADOS_2026) == -2


def test_reparos_ir2022_con_el_feriado_del_23_de_mayo_de_2025():
    # Lectura del acta borrador el jueves 15-may-2025; 20 días hábiles (art. 262 RALRTI). El viernes 23-may-2025 fue
    # feriado (Batalla de Pichincha trasladada), así que el plazo vence el viernes 13-jun-2025, no el 12.
    libres = {date(2025, 5, 2), date(2025, 5, 23)}
    assert vencimiento(date(2025, 5, 15), 20, libres) == date(2025, 6, 13)
    assert vencimiento(date(2025, 5, 15), 20, set()) == date(2025, 6, 12)


def test_reparos_ir2021_vencen_el_4_de_agosto_de_2023():
    # Lectura del borrador IR 2021 el viernes 7-jul-2023; el escrito de reparos entró el 4-ago-2023, el último día.
    assert vencimiento(date(2023, 7, 7), 20, {date(2023, 8, 11)}) == date(2023, 8, 4)
