"""Exportable de glosas: hojas, fórmulas vivas y datos del caso semilla."""

import io

from openpyxl import load_workbook

from torres_tds.api.migrar import migrar
from torres_tds.glosas import exportar
from torres_tds.semilla.caso import cargar


def test_exportable_de_glosas(conn):
    migrar(conn, salida=io.StringIO())
    eid = cargar(conn)
    wb = load_workbook(io.BytesIO(exportar.exportar(conn, eid)))
    assert wb.sheetnames == ["Resumen", "Glosas", "Por causal"]
    ws = wb["Glosas"]
    cab = [c.value for c in ws[6]]
    assert cab[0] == "N.°" and "¿Se acepta?" in cab and "Valor a la liquidación" in cab
    assert ws.max_row >= 7 + 38                                   # 38 glosas del caso semilla + total
    assert str(ws["N7"].value).startswith("=IF(AND(ISNUMBER(")    # desvanecido con fórmula
    assert "SUBTOTAL" in str(ws.cell(ws.max_row, 10).value)
    assert "COUNTIF" in str(wb["Por causal"]["B7"].value)
