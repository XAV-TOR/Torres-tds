"""Exportable de glosas en Excel, con la estructura del papel de trabajo de la firma (PT de conciliación).

Hojas:
- Resumen: datos del caso e indicadores calculados con fórmulas sobre la hoja Glosas.
- Glosas: una fila por glosa con su valor en el borrador y en el acta final (cuadro y página), lo desvanecido,
  el estado, la postura y la jurisprudencia de su causal; más columnas de trabajo para el equipo (¿se acepta?,
  información por gestionar, observación, documentos para justificar) y el valor que pasa a la liquidación.
- Por causal: totales por causal con fórmulas, y lo que dice la jurisprudencia de cada una.

Marca Torres: azul #004987, gris #76777A y blanco; Century Gothic en títulos y Calibri en el texto. Verde y rojo solo
como colores de estado. Las fórmulas quedan vivas: si el equipo cambia «¿Se acepta?», la liquidación se recalcula.
"""

from __future__ import annotations

import io
import os
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as Imagen
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from ..patrocinados.precedentes import por_causal
from .resumen import glosas as listar_glosas

AZUL, GRIS = "004987", "76777A"
TITULO = Font(name="Century Gothic", size=16, bold=True, color=AZUL)
SUBTITULO = Font(name="Century Gothic", size=11, bold=True, color=GRIS)
TEXTO = Font(name="Calibri", size=10)
NEGRITA = Font(name="Calibri", size=10, bold=True)
CABECERA = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONDO_CABECERA = PatternFill("solid", fgColor=AZUL)
FONDO_EDITABLE = PatternFill("solid", fgColor="FFF8E1")        # celdas que llena el equipo
FONDO_TOTAL = PatternFill("solid", fgColor="E3ECF5")
LINEA = Border(bottom=Side(style="thin", color="D9D9D9"))
MONEDA = '#,##0.00;[Red]-#,##0.00;"–"'
ESTADO = {"RATIFICADA": "Ratificada", "REDUCIDA": "Reducida", "DESVANECIDA": "Desvanecida",
          "POR_CONFIRMAR": "Por confirmar", "RECLASIFICACION": "Reclasificación", "SIN_BORRADOR": "Sin borrador"}

COLUMNAS = [  # (título, ancho, clave o None si es fórmula/editable)
    ("N.°", 5, "n"), ("Casilla", 11, "casilla"), ("Sección", 16, "seccion"), ("Concepto de la glosa", 46, "concepto"),
    ("Causal", 22, "causal"), ("Base legal", 22, "base_legal"), ("Afecta", 14, "afecta"),
    ("Cuadro borrador", 12, "cuadro_b"), ("Pág. borrador", 10, "pagina_b"), ("Valor borrador", 14, "valor_borrador"),
    ("Cuadro acta", 12, "cuadro_f"), ("Pág. acta", 10, "pagina_f"), ("Valor acta final", 14, "valor_final"),
    ("Desvanecido", 14, None), ("Estado", 14, "estado"), ("Postura", 14, "postura"),
    ("Jurisprudencia (a favor / en contra)", 18, "juris"),
    ("¿Se acepta?", 10, None), ("Información por gestionar", 30, None), ("Observación", 30, None),
    ("Documentos para justificar", 30, None), ("Valor a la liquidación", 15, None),
]
COL = {t: get_column_letter(i + 1) for i, (t, _, _) in enumerate(COLUMNAS)}


def _datos(conn, expediente_id: int) -> tuple[dict, list[dict]]:
    caso = conn.execute(
        """select c.razon_social, c.ruc, e.impuesto, e.ejercicio, e.administracion, e.estado, e.canton
           from expediente e join cliente c on c.id = e.cliente_id where e.id = %s""", (expediente_id,)).fetchone()
    if not caso:
        raise ValueError("expediente no encontrado")
    caso = dict(zip(("razon_social", "ruc", "impuesto", "ejercicio", "administracion", "estado", "canton"), caso))
    extra = {gid: (base, cb, pb, cf, pf) for gid, base, cb, pb, cf, pf in conn.execute(
        """select g.id, g.base_legal,
                  vb.cuadro, vb.pagina, vf.cuadro, vf.pagina
           from glosa g
           left join lateral (select v.cuadro, v.pagina from glosa_valor v join acto a on a.id = v.acto_id
                              where v.glosa_id = g.id and a.etapa = 'BORRADOR' limit 1) vb on true
           left join lateral (select v.cuadro, v.pagina from glosa_valor v join acto a on a.id = v.acto_id
                              where v.glosa_id = g.id and a.etapa = 'ACTA_FINAL' limit 1) vf on true
           where g.expediente_id = %s""", (expediente_id,)).fetchall()}
    juris = {c["causal"].lower(): c for c in por_causal(conn)}
    filas = []
    for n, g in enumerate(listar_glosas(conn, expediente_id), 1):
        base, cb, pb, cf, pf = extra.get(g["id"], (None,) * 5)
        j = juris.get((g["causal"] or "").lower())
        filas.append({**g, "n": n, "base_legal": base, "cuadro_b": cb, "pagina_b": pb, "cuadro_f": cf, "pagina_f": pf,
                      "estado": ESTADO.get(g["estado"], g["estado"]),
                      "juris": f"{j['favorables']} / {j['desfavorables']}" if j else "sin precedentes"})
    return caso, filas


def _encabezado(ws, titulo: str, caso: dict, logo: Path | None, col: str = "A") -> int:
    """Logo arriba (fila 1) y debajo título, caso y fecha; devuelve la fila donde empieza la tabla."""
    if logo:
        img = Imagen(str(logo))
        img.height, img.width = 40, int(40 * img.width / img.height)
        ws.add_image(img, f"{col}1")
    ws.row_dimensions[1].height = 34
    ws[f"{col}2"], ws[f"{col}2"].font = titulo, TITULO
    ws[f"{col}3"] = f"{caso['razon_social']} · RUC {caso['ruc']} · {caso['impuesto']} {caso['ejercicio']}"
    ws[f"{col}3"].font = SUBTITULO
    ws[f"{col}4"] = f"Torres Business & Law Firm · Torres TDS · exportado el {date.today():%d-%m-%Y}"
    ws[f"{col}4"].font = Font(name="Calibri", size=9, italic=True, color=GRIS)
    ws.row_dimensions[2].height = 24
    return 6


def exportar(conn, expediente_id: int) -> bytes:
    caso, filas = _datos(conn, expediente_id)
    logo = next((p for p in (Path(os.environ.get("TORRES_TDS_WEB", "web/dist")) / "brand" / "logo-azul.png",
                             Path(__file__).resolve().parents[3] / "web" / "public" / "brand" / "logo-azul.png") if p.exists()), None)
    wb = Workbook()

    # --- Glosas ---------------------------------------------------------------------------------------------
    ws = wb.active
    ws.title = "Glosas"
    fila0 = _encabezado(ws, "Matriz de glosas", caso, logo)
    for i, (t, ancho, _) in enumerate(COLUMNAS, 1):
        c = ws.cell(fila0, i, t)
        c.font, c.fill = CABECERA, FONDO_CABECERA
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.row_dimensions[fila0].height = 32
    primera = fila0 + 1
    for k, g in enumerate(filas):
        r = primera + k
        for i, (t, _, clave) in enumerate(COLUMNAS, 1):
            c = ws.cell(r, i)
            if clave:
                v = g.get(clave)
                c.value = float(v) if clave in ("valor_borrador", "valor_final") and v is not None else v
            c.font, c.border = TEXTO, LINEA
            c.alignment = Alignment(wrap_text=t in ("Concepto de la glosa", "Información por gestionar", "Observación",
                                                    "Documentos para justificar", "Base legal"), vertical="top")
        vb, vf, ac = f"{COL['Valor borrador']}{r}", f"{COL['Valor acta final']}{r}", f"{COL['¿Se acepta?']}{r}"
        ws[f"{COL['Desvanecido']}{r}"] = f'=IF(AND(ISNUMBER({vb}),ISNUMBER({vf})),{vb}-{vf},"")'
        # Si se acepta, pasa a la liquidación el valor del acta final (o el del borrador si aún no hay acta final)
        ws[f"{COL['Valor a la liquidación']}{r}"] = f'=IF({ac}="sí",IF(ISNUMBER({vf}),{vf},N({vb})),0)'
        for t in ("¿Se acepta?", "Información por gestionar", "Observación", "Documentos para justificar"):
            ws[f"{COL[t]}{r}"].fill = FONDO_EDITABLE
        for t in ("Valor borrador", "Valor acta final", "Desvanecido", "Valor a la liquidación"):
            ws[f"{COL[t]}{r}"].number_format = MONEDA
    ultima = primera + len(filas) - 1
    total = ultima + 1
    ws[f"{COL['Concepto de la glosa']}{total}"] = "TOTAL (solo filas visibles con el filtro)"
    for t in ("Valor borrador", "Valor acta final", "Desvanecido", "Valor a la liquidación"):
        col = COL[t]
        ws[f"{col}{total}"] = f"=SUBTOTAL(9,{col}{primera}:{col}{ultima})"
        ws[f"{col}{total}"].number_format = MONEDA
    for i in range(1, len(COLUMNAS) + 1):
        c = ws.cell(total, i)
        c.font, c.fill = NEGRITA, FONDO_TOTAL
    sino = DataValidation(type="list", formula1='"sí,no"', allow_blank=True)
    ws.add_data_validation(sino)
    sino.add(f"{COL['¿Se acepta?']}{primera}:{COL['¿Se acepta?']}{ultima}")
    rango_estado = f"{COL['Estado']}{primera}:{COL['Estado']}{ultima}"
    for texto, color in (("Desvanecida", "1E7B4A"), ("Reducida", "1E7B4A"), ("Ratificada", "B3261E"),
                         ("Por confirmar", "B45F06")):
        ws.conditional_formatting.add(rango_estado, CellIsRule(operator="equal", formula=[f'"{texto}"'],
                                                               font=Font(name="Calibri", size=10, bold=True, color=color)))
    ws.conditional_formatting.add(f"A{primera}:{get_column_letter(len(COLUMNAS))}{ultima}",
                                  FormulaRule(formula=[f'${COL["¿Se acepta?"]}{primera}="sí"'],
                                              fill=PatternFill("solid", fgColor="EEF4EA")))
    ws.auto_filter.ref = f"A{fila0}:{get_column_letter(len(COLUMNAS))}{ultima}"
    ws.freeze_panes = ws[f"{COL['Causal']}{primera}"]
    ws.sheet_view.showGridLines = False

    # --- Por causal -----------------------------------------------------------------------------------------
    pc = wb.create_sheet("Por causal")
    f0 = _encabezado(pc, "Glosas por causal", caso, logo)
    cab = ["Causal", "Glosas", "Valor borrador", "Valor acta final", "Desvanecido", "% desvanecido", "Aceptadas (sí)",
           "Precedentes a favor", "Precedentes en contra"]
    anchos = [30, 9, 15, 15, 15, 12, 15, 12, 12]
    for i, (t, a) in enumerate(zip(cab, anchos), 1):
        c = pc.cell(f0, i, t)
        c.font, c.fill, c.alignment = CABECERA, FONDO_CABECERA, Alignment(wrap_text=True, horizontal="center")
        pc.column_dimensions[get_column_letter(i)].width = a
    juris = {c["causal"].lower(): c for c in por_causal(conn)}
    rango = lambda t: f"Glosas!${COL[t]}${primera}:${COL[t]}${ultima}"  # noqa: E731
    causales = sorted({g["causal"] or "Sin causal" for g in filas})
    for k, causal in enumerate(causales):
        r = f0 + 1 + k
        crit = f"$A{r}"
        pc[f"A{r}"] = causal
        pc[f"B{r}"] = f"=COUNTIF({rango('Causal')},{crit})"
        pc[f"C{r}"] = f"=SUMIF({rango('Causal')},{crit},{rango('Valor borrador')})"
        pc[f"D{r}"] = f"=SUMIF({rango('Causal')},{crit},{rango('Valor acta final')})"
        pc[f"E{r}"] = f"=SUMIF({rango('Causal')},{crit},{rango('Desvanecido')})"
        pc[f"F{r}"] = f'=IF(C{r}>0,E{r}/C{r},"")'
        pc[f"G{r}"] = f'=SUMIF({rango("Causal")},{crit},{rango("Valor a la liquidación")})'
        j = juris.get(causal.lower())
        pc[f"H{r}"], pc[f"I{r}"] = (j["favorables"], j["desfavorables"]) if j else (0, 0)
        for col in "CDEG":
            pc[f"{col}{r}"].number_format = MONEDA
        pc[f"F{r}"].number_format = "0.0%"
        for i in range(1, 10):
            pc.cell(r, i).font, pc.cell(r, i).border = TEXTO, LINEA
    tr = f0 + 1 + len(causales)
    pc[f"A{tr}"] = "TOTAL"
    for col in "BCDEGHI":
        pc[f"{col}{tr}"] = f"=SUM({col}{f0 + 1}:{col}{tr - 1})"
        if col in "CDEG":
            pc[f"{col}{tr}"].number_format = MONEDA
    pc[f"F{tr}"] = f'=IF(C{tr}>0,E{tr}/C{tr},"")'
    pc[f"F{tr}"].number_format = "0.0%"
    for i in range(1, 10):
        pc.cell(tr, i).font, pc.cell(tr, i).fill = NEGRITA, FONDO_TOTAL
    pc.sheet_view.showGridLines = False

    # --- Resumen (primera hoja) -----------------------------------------------------------------------------
    rs = wb.create_sheet("Resumen", 0)
    f = _encabezado(rs, "Resumen del caso", caso, logo, "D")
    rs.column_dimensions["A"].width, rs.column_dimensions["B"].width = 4, 4
    rs.column_dimensions["D"].width, rs.column_dimensions["E"].width = 48, 44
    datos = [("Patrocinado", caso["razon_social"]), ("RUC", caso["ruc"]), ("Impuesto y ejercicio", f"{caso['impuesto']} {caso['ejercicio']}"),
             ("Administración", caso["administracion"] or "—"), ("Cantón", (caso["canton"] or "—").title()),
             ("Estado del expediente", caso["estado"])]
    for k, (a, b) in enumerate(datos):
        rs[f"D{f + k}"], rs[f"E{f + k}"] = a, b
        rs[f"D{f + k}"].font, rs[f"E{f + k}"].font = NEGRITA, TEXTO
    g0 = f + len(datos) + 1
    rs[f"D{g0}"] = "Indicadores (se recalculan con la hoja Glosas)"
    rs[f"D{g0}"].font = SUBTITULO
    gl = "Glosas!"
    indicadores = [
        ("Glosas", f"=COUNTA({gl}{COL['Concepto de la glosa']}{primera}:{COL['Concepto de la glosa']}{ultima})", None),
        ("Glosado en el acta borrador", f"={gl}{COL['Valor borrador']}{total}", MONEDA),
        ("Quedó en el acta final", f"={gl}{COL['Valor acta final']}{total}", MONEDA),
        ("Desvanecido con reparos", f"={gl}{COL['Desvanecido']}{total}", MONEDA),
        ("% desvanecido", f'=IF(E{g0 + 2}>0,E{g0 + 4}/E{g0 + 2},"")', "0.0%"),
        ("Aceptado por el patrocinado (pasa a la liquidación)", f"={gl}{COL['Valor a la liquidación']}{total}", MONEDA),
        ("Glosas por confirmar", f'=COUNTIF({gl}{COL["Estado"]}{primera}:{COL["Estado"]}{ultima},"Por confirmar")', None),
    ]
    for k, (a, formula, formato) in enumerate(indicadores, 1):
        r = g0 + k
        rs[f"D{r}"], rs[f"E{r}"] = a, formula
        rs[f"D{r}"].font, rs[f"E{r}"].font = TEXTO, NEGRITA
        rs[f"D{r}"].border = rs[f"E{r}"].border = LINEA
        if formato:
            rs[f"E{r}"].number_format = formato
    nota = g0 + len(indicadores) + 2
    rs[f"D{nota}"] = ("Las celdas amarillas de la hoja Glosas las llena el equipo. Los valores del SRI vienen del sistema "
                      "y se verifican contra el acta (cuadro y página) antes de usarlos en un escrito.")
    rs[f"D{nota}"].font = Font(name="Calibri", size=9, italic=True, color=GRIS)
    rs[f"D{nota}"].alignment = Alignment(wrap_text=True)
    rs.merge_cells(f"D{nota}:H{nota}")
    rs.row_dimensions[nota].height = 30
    rs.sheet_view.showGridLines = False

    for hoja, horizontal in ((rs, False), (ws, True), (pc, True)):
        hoja.page_setup.orientation = "landscape" if horizontal else "portrait"
        hoja.page_setup.fitToWidth, hoja.page_setup.fitToHeight = 1, 0
        hoja.sheet_properties.pageSetUpPr.fitToPage = True
        hoja.print_options.horizontalCentered = True
        hoja.oddFooter.center.text = "Torres Business & Law Firm · Confidencial · Página &P de &N"
    ws.print_title_rows = f"{fila0}:{fila0}"

    salida = io.BytesIO()
    wb.save(salida)
    return salida.getvalue()
