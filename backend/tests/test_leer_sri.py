"""Lector de documentos del SRI (texto inventado con el formato de la Zonal; ningún dato real de clientes)."""

from datetime import date

from torres_tds.documentos.leer_sri import leer

ORDEN = """SERVICIO DE RENTAS INTERNAS
DIRECCIÓN ZONAL 6
DEPARTAMENTO DE AUDITORIA TRIBUTARIA
ORDEN DE DETERMINACIÓN Nro. DZ6-APNDETC26-00000099-M
... dispone el inicio del proceso de determinación de la obligación tributaria correspondiente al IMPUESTO A LA
RENTA DEL EJERCICIO FISCAL 2024 del sujeto pasivo detallado a continuación; para el efecto, designa como
funcionaria responsable a Ana Pérez Soto y como auditora alterna a Luisa Mora Vega, para que lleven a cabo
Sujeto pasivo:        EJEMPLO DEL AUSTRO S.A.
RUC:                  0190000000001
Contador actual:      ROJAS LEON PEDRO JOSE        RUC del contador actual: 0100000000001
Lugar y fecha de emisión:  Cuenca, 3 de marzo de 2026
NOTIFÍQUESE.- CUENCA a, 3 de marzo de 2026
          PAREDES LUNA JUAN CARLOS
   JEFE ZONAL DE DEPARTAMENTO DE AUDITORIA TRIBUTARIA
"""

REQUERIMIENTO = """DIRECCIÓN ZONAL 6
Oficio Nro.        DZ6-APNORIC26-00000120-M
Asunto:            Requerimiento de información
Sujeto pasivo:     EJEMPLO DEL AUSTRO S.A.
RUC:               0190000000001
... correspondiente al ejercicio fiscal 2024 ... La totalidad de la información deberá ser presentada en el plazo
de 10 (diez) días hábiles, contabilizados a partir del día siguiente al de notificación ... trámite Nro. 1010120260000001
NOTIFÍQUESE.- CUENCA a, 10 de abril de 2026 PAREDES LUNA JUAN CARLOS JEFE ZONAL
"""

EXTINCION = """RESOLUCIÓN Nro. DZ6-ASOREXC26-00000002-M
Asunto: Resolución de extinción  RUC: 0190000000001 Sujeto Pasivo: EJEMPLO DEL AUSTRO S.A. Actividad
... se conminó al contribuyente, para que en el plazo de veinte días hábiles presente la declaración ...
NOTIFÍQUESE.- CUENCA a, 5 de mayo de 2026 PAREDES LUNA JUAN CARLOS JEFE ZONAL
"""


def valores(texto):
    r = leer(texto)
    return r.tipo, {k: v.valor for k, v in r.datos.items()}


def test_orden_de_determinacion():
    tipo, d = valores(ORDEN)
    assert tipo == "ORDEN" and d["numero"] == "DZ6-APNDETC26-00000099-M"
    assert (d["ruc"], d["razon_social"], d["ejercicio"]) == ("0190000000001", "EJEMPLO DEL AUSTRO S.A.", 2024)
    assert d["impuesto"] == "Impuesto a la Renta" and d["administracion"] == "SRI Dirección Zonal 6"
    assert d["fecha_emision"] == date(2026, 3, 3) and d["ciudad"] == "Cuenca"
    assert (d["auditor_responsable"], d["auditor_alterno"]) == ("Ana Pérez Soto", "Luisa Mora Vega")
    assert d["firmado_por"] == "Paredes Luna Juan Carlos" and d["contador_actual"] == "Rojas Leon Pedro Jose"


def test_requerimiento_con_plazo_y_tramite():
    tipo, d = valores(REQUERIMIENTO)
    assert tipo == "REQUERIMIENTO" and d["plazo_dias"] == 10 and d["tramite"] == "1010120260000001"
    assert d["fecha_emision"] == date(2026, 4, 10) and d["ejercicio"] == 2024


def test_resolucion_no_toma_plazos_citados():
    tipo, d = valores(EXTINCION)
    assert tipo == "RESOLUCION_PAGO" and "plazo_dias" not in d
