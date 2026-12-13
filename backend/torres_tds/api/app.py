"""API web de Torres TDS (FastAPI). Sirve también la interfaz compilada (web/dist) en la misma dirección.

    TORRES_TDS_DB=postgresql://... uvicorn torres_tds.api.app:app --reload
"""

from __future__ import annotations

import os
import shutil
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..documentos import folios
from ..glosas import resumen as glosas_resumen
from ..jurisprudencia import bandeja, pendientes
from ..plazos import calendario
from ..patrocinados import buscar as buscador, panel, precedentes
from ..procesos import cronologia, importar
from .db import conexion

app = FastAPI(title="Torres TDS", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

# Almacenamiento local de documentos de expedientes (volumen propio; nunca dentro del repositorio)
EXPEDIENTES = Path(os.environ.get("TORRES_TDS_EXPEDIENTES", "/expedientes"))


@app.get("/api/salud")
def salud(conn=Depends(conexion)):
    conn.execute("select 1")
    return {"estado": "ok"}


@app.get("/api/expedientes")
def expedientes(conn=Depends(conexion)):
    filas = conn.execute(
        """select e.id, c.ruc, c.razon_social, e.impuesto, e.ejercicio, e.via_procesal, e.estado, e.canton
           from expediente e join cliente c on c.id = e.cliente_id order by e.id desc""").fetchall()
    claves = ("id", "ruc", "razon_social", "impuesto", "ejercicio", "via_procesal", "estado", "canton")
    return [dict(zip(claves, f)) for f in filas]


def _expediente(conn, expediente_id: int) -> None:
    if not conn.execute("select 1 from expediente where id = %s", (expediente_id,)).fetchone():
        raise HTTPException(404, "expediente no encontrado")


@app.get("/api/expedientes/{expediente_id}/glosas.xlsx")
def exportar_glosas(expediente_id: int, conn=Depends(conexion)):
    """Matriz de glosas en Excel (estructura del papel de trabajo de la firma, con fórmulas vivas)."""
    from fastapi.responses import Response
    from ..glosas import exportar
    _expediente(conn, expediente_id)
    nombre = conn.execute("select c.razon_social || ' ' || e.impuesto || ' ' || e.ejercicio from expediente e "
                          "join cliente c on c.id = e.cliente_id where e.id = %s", (expediente_id,)).fetchone()[0]
    import unicodedata
    from urllib.parse import quote
    archivo = "Glosas " + "".join(ch for ch in nombre if ch.isalnum() or ch in " -")[:80] + ".xlsx"
    simple = unicodedata.normalize("NFKD", archivo).encode("ascii", "ignore").decode()
    return Response(exportar.exportar(conn, expediente_id),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f"attachment; filename=\"{simple}\"; filename*=UTF-8''{quote(archivo)}"})


@app.get("/api/expedientes/{expediente_id}/glosas")
def glosas(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return glosas_resumen.glosas(conn, expediente_id)


@app.get("/api/expedientes/{expediente_id}/resumen")
def resumen(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return glosas_resumen.resumen(conn, expediente_id)


@app.post("/api/documentos/leer")
def leer_documento(archivo: UploadFile = File(...), expediente_id: int | None = Form(None), conn=Depends(conexion)):
    """Lee un PDF del SRI y PROPONE sus datos (tipo de acto, número, fechas, plazo, trámite, auditores…).

    No guarda nada: el abogado revisa y confirma. Con `expediente_id` avisa si el RUC o el ejercicio no coinciden.
    """
    from ..documentos import leer_sri
    if not (archivo.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "se espera un PDF")
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "documento.pdf"
        with open(ruta, "wb") as f:
            shutil.copyfileobj(archivo.file, f)
        lectura = leer_sri.leer_pdf(ruta)
        lectura["huella"] = folios.huella(ruta)
    ya = conn.execute("select a.id, a.etapa, a.numero from documento d join acto a on a.id = d.acto_id "
                      "where d.sha256 = %s limit 1", (lectura["huella"],)).fetchone()
    if ya:
        lectura["avisos"].insert(0, f"Este mismo archivo ya está cargado en el acto {ya[2] or ya[1]}")
    if expediente_id:
        exp = conn.execute("select c.ruc, e.ejercicio from expediente e join cliente c on c.id = e.cliente_id "
                           "where e.id = %s", (expediente_id,)).fetchone()
        d = lectura["datos"]
        if exp and "ruc" in d and d["ruc"]["valor"] != exp[0]:
            lectura["avisos"].insert(0, f"El RUC del documento ({d['ruc']['valor']}) no es el de este expediente ({exp[0]})")
        if exp and "ejercicio" in d and d["ejercicio"]["valor"] != exp[1]:
            lectura["avisos"].insert(0, f"El documento es del ejercicio {d['ejercicio']['valor']}, no del {exp[1]}")
    return lectura


@app.post("/api/documentos/folios")
def control_de_folios(archivo: UploadFile = File(...), acto_id: int | None = Form(None),
                      total: int | None = Form(None), conn=Depends(conexion)):
    """Recibe el PDF escaneado de un acto y devuelve su control de folios.

    Con `acto_id`, guarda el archivo en el almacenamiento local de expedientes y registra el documento con su huella.
    """
    if not (archivo.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "se espera un PDF")
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "documento.pdf"
        with open(ruta, "wb") as f:
            shutil.copyfileobj(archivo.file, f)
        huella = folios.huella(ruta)
        lecturas, textos = folios.leer_numeros(ruta)
        resultado = folios.controlar(lecturas, textos, total)
        documento_id = None
        if acto_id is not None:
            if not conn.execute("select 1 from acto where id = %s", (acto_id,)).fetchone():
                raise HTTPException(404, "acto no encontrado")
            destino = EXPEDIENTES / str(acto_id) / f"{huella}.pdf"
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ruta, destino)
            with conn.transaction():
                documento_id = conn.execute(
                    """insert into documento (acto_id, nombre_archivo, ruta_local, sha256, paginas_declaradas,
                       paginas_reales, paginas_faltantes, paginas_duplicadas) values (%s,%s,%s,%s,%s,%s,%s,%s)
                       returning id""",
                    (acto_id, archivo.filename, str(destino), huella, resultado.total_declarado,
                     resultado.paginas_unicas, _texto_rangos(resultado.faltantes),
                     ",".join(f"{a}={b}" for a, b in resultado.duplicadas) or None)).fetchone()[0]
                for i, texto in enumerate(textos, start=1):
                    conn.execute("insert into pagina_ocr (documento_id, pagina_pdf, pagina_acto, texto) "
                                 "values (%s, %s, %s, %s)", (documento_id, i, resultado.asignacion.get(i), texto))
    return {
        "documento_id": documento_id,
        "sha256": huella,
        "resumen": resultado.resumen(),
        "total_declarado": resultado.total_declarado,
        "paginas_pdf": resultado.paginas_pdf,
        "paginas_unicas": resultado.paginas_unicas,
        "faltantes": [{"desde": a, "hasta": b} for a, b in resultado.faltantes],
        "duplicadas": [{"pagina_pdf": a, "repite": b} for a, b in resultado.duplicadas],
        "adicionales": resultado.adicionales,
        "por_verificar": [{"pagina_pdf": p, "desde": a, "hasta": b} for p, (a, b) in resultado.dudosas.items()],
    }


# --- Expediente desde la orden: cronología, requerimientos, plazos y bitácora ---------------------------------------
USUARIO = os.environ.get("TORRES_TDS_USUARIO", "usuario local")   # hasta que exista el inicio de sesión


class NuevoExpediente(BaseModel):
    ruc: str = Field(min_length=10, max_length=13)
    razon_social: str
    impuesto: str
    ejercicio: int
    administracion: str | None = None
    orden_numero: str
    orden_emision: date | None = None
    orden_notificacion: date | None = None
    auditor_responsable: str | None = None
    auditor_alterno: str | None = None
    contador_ejercicio: str | None = None
    contador_actual: str | None = None


class NuevoActo(BaseModel):
    etapa: str
    numero: str | None = None
    asunto: str | None = None
    origen: str = "SRI"
    tramite: str | None = None
    firmado_por: str | None = None
    responde_a: int | None = None
    fecha_emision: date | None = None
    fecha_notificacion: date | None = None
    plazo_dias: int | None = None
    plazo_fuente: str | None = None
    amplia_plazo_de: int | None = None
    cumple_plazo: int | None = None          # id del plazo que este escrito cumple


class Item(BaseModel):
    numero: str
    descripcion: str
    casilla: str | None = None
    monto_referencia: Decimal | None = None
    responsable: str | None = None


class CambioItem(BaseModel):
    estado: str | None = None
    entregado_en: int | None = None
    responsable: str | None = None
    observacion: str | None = None


def _valor(e: ValueError):
    raise HTTPException(400, str(e))


@app.post("/api/expedientes")
def abrir_expediente(datos: NuevoExpediente, conn=Depends(conexion)):
    try:
        eid = cronologia.abrir_expediente(conn, usuario=USUARIO, **datos.model_dump())
        orden = conn.execute("select id from acto where expediente_id = %s and etapa = 'ORDEN' order by id limit 1",
                             (eid,)).fetchone()
        return {"expediente_id": eid, "orden_acto_id": orden[0] if orden else None}
    except ValueError as e:
        _valor(e)


@app.get("/api/expedientes/{expediente_id}/cronologia")
def ver_cronologia(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return cronologia.cronologia(conn, expediente_id)


@app.post("/api/expedientes/{expediente_id}/actos")
def registrar_acto(expediente_id: int, datos: NuevoActo, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    campos = datos.model_dump()
    cumple = campos.pop("cumple_plazo")
    try:
        with conn.transaction():
            acto = cronologia.registrar_acto(conn, expediente_id=expediente_id, usuario=USUARIO, **campos)
            if cumple:
                cronologia.cumplir_plazo(conn, cumple, datos.fecha_emision or datos.fecha_notificacion or date.today(),
                                         USUARIO)
    except ValueError as e:
        _valor(e)
    return {"acto_id": acto}


@app.post("/api/actos/{acto_id}/items")
def agregar_items(acto_id: int, items: list[Item], conn=Depends(conexion)):
    if not conn.execute("select 1 from acto where id = %s and etapa = 'REQUERIMIENTO'", (acto_id,)).fetchone():
        raise HTTPException(404, "requerimiento no encontrado")
    with conn.transaction():
        return {"items": cronologia.agregar_items(conn, acto_id, [i.model_dump() for i in items], USUARIO)}


@app.get("/api/expedientes/{expediente_id}/requerimientos")
def ver_items(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return cronologia.items(conn, expediente_id)


@app.patch("/api/items/{item_id}")
def cambiar_item(item_id: int, cambios: CambioItem, conn=Depends(conexion)):
    try:
        cronologia.actualizar_item(conn, item_id, cambios.model_dump(exclude_unset=True), USUARIO)
    except ValueError as e:
        _valor(e)
    return {"ok": True}


@app.get("/api/expedientes/{expediente_id}/bitacora")
def ver_bitacora(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return cronologia.historial(conn, expediente_id)


@app.get("/api/plazos/calcular")
def calcular_plazo(notificacion: date, dias: int, canton: str | None = None, conn=Depends(conexion)):
    """Calculadora: vencimiento de un plazo en días hábiles desde una notificación (con los feriados del cantón)."""
    try:
        return {"vencimiento": calendario.vencimiento(notificacion, dias, cronologia.feriados(conn, canton))}
    except ValueError as e:
        _valor(e)


@app.post("/api/importar")
def importar_expediente(datos: dict, conn=Depends(conexion)):
    """Carga un expediente completo desde el JSON descrito en procesos/importar.py (datos fuera del repositorio)."""
    try:
        return importar.importar(conn, datos, USUARIO)
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"no se pudo importar: {e}")


# --- Patrocinados: la empresa arriba, sus expedientes adentro ------------------------------------------------------
@app.get("/api/patrocinados")
def lista_patrocinados(conn=Depends(conexion)):
    return panel.patrocinados(conn)


@app.get("/api/patrocinados/{cliente_id}")
def ficha_patrocinado(cliente_id: int, conn=Depends(conexion)):
    f = panel.ficha(conn, cliente_id)
    if f is None:
        raise HTTPException(404, "patrocinado no encontrado")
    return f


@app.get("/api/alertas")
def alertas(conn=Depends(conexion)):
    return panel.alertas(conn)


@app.get("/api/conflictos")
def conflictos(nombre: str, conn=Depends(conexion)):
    """Control de conflicto de intereses: ¿es contraparte de algún patrocinado?"""
    return panel.conflictos(conn, nombre)


@app.post("/api/patrocinados/importar")
def importar_ficha(datos: dict, conn=Depends(conexion)):
    try:
        return panel.importar_ficha(conn, datos, USUARIO)
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"no se pudo importar: {e}")


# --- Precedentes ----------------------------------------------------------------------------------------------------
@app.get("/api/precedentes")
def lista_precedentes(causal: str | None = None, conn=Depends(conexion)):
    return {"precedentes": precedentes.listar(conn, causal), "por_causal": precedentes.por_causal(conn),
            "causas": precedentes.causas(conn)}


@app.get("/api/buscar")
def buscar_jurisprudencia(q: str, limite: int = 20, conn=Depends(conexion)):
    """Busca en las fichas: regla, materia, causales, resumen, criterios y texto oficial."""
    return {"resultados": buscador.buscar(conn, q, limite)}


@app.get("/api/glosas/{glosa_id}/precedentes")
def precedentes_de_glosa(glosa_id: int, conn=Depends(conexion)):
    try:
        return buscador.sugeridos(conn, glosa_id)
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.get("/api/expedientes/{expediente_id}/exposicion")
def exposicion_expediente(expediente_id: int, conn=Depends(conexion)):
    """Exposición NIC 37: monto en juego por glosa, calificación sugerida por la jurisprudencia y la confirmada."""
    from ..glosas import exposicion
    _expediente(conn, expediente_id)
    return exposicion.exposicion(conn, expediente_id)


class Calificacion(BaseModel):
    calificacion: str = Field(pattern="^(PROBABLE|POSIBLE|REMOTA)$")
    fundamento: str | None = None


@app.post("/api/glosas/{glosa_id}/calificacion")
def calificar_glosa(glosa_id: int, datos: Calificacion, conn=Depends(conexion)):
    from ..glosas import exposicion
    try:
        return {"id": exposicion.calificar(conn, glosa_id, datos.calificacion, datos.fundamento, USUARIO)}
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.get("/api/patrocinados/{cliente_id}/reporte")
def reporte_patrocinado(cliente_id: int, conn=Depends(conexion)):
    """Reporte de una página: casos, montos, exposición NIC 37, plazos cercanos y caducidades abiertas."""
    from ..patrocinados import reporte
    r = reporte.reporte(conn, cliente_id)
    if r is None:
        raise HTTPException(404, "patrocinado no encontrado")
    return r


@app.post("/api/causas/{causa_id}")
def actualizar_causa(causa_id: int, datos: dict, conn=Depends(conexion)):
    """Estado de la causa, tipo de acción, cuantía, objeto y actos impugnados; cada cambio va a la bitácora."""
    try:
        precedentes.actualizar_causa(conn, causa_id, datos, USUARIO)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:                    # p. ej. un estado que no existe: lo rechaza la base
        raise HTTPException(400, f"dato inválido: {e}")
    return {"ok": True}


@app.post("/api/precedentes/importar")
def importar_precedentes(datos: dict, conn=Depends(conexion)):
    try:
        return {"nuevos": precedentes.importar(conn, datos["precedentes"], USUARIO)}
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"no se pudo importar: {e}")


@app.post("/api/precedentes/leer")
async def leer_sentencia(archivo: UploadFile = File(...)):
    """Lee una sentencia o una edición del Registro Oficial (PDF con texto) y propone las fichas que encuentra.

    No guarda nada: el abogado completa la regla, el resultado y las causales, y recién entonces se importa.
    """
    from ..jurisprudencia import registro_oficial as ro
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "sentencia.pdf"
        with ruta.open("wb") as f:
            shutil.copyfileobj(archivo.file, f)
        texto = ro.texto(ruta)
    if len(texto.strip()) < 200:
        raise HTTPException(400, "el PDF no tiene texto: es una imagen escaneada (pásalo antes por el OCR)")
    encontradas = ro.separar(texto, archivo.filename or "sentencia")
    if not encontradas:
        plano = " ".join(texto.split())
        encontradas = [ro.Sentencia("", archivo.filename or "", 1, None, None, None, plano[:1200])]
    return {"sentencias": [ro.asdict(x) for x in encontradas], "tributaria": ro.es_tributaria(texto)}


@app.post("/api/precedentes/{precedente_id}/verificar")
def verificar_precedente(precedente_id: int, conn=Depends(conexion)):
    precedentes.verificar(conn, precedente_id, USUARIO)
    return {"ok": True}


# --- Jurisprudencia: lista «Por conseguir», bandeja y contraste ----------------------------------------------------
@app.get("/api/jurisprudencia/pendientes")
def listar_pendientes(estado: str | None = None, conn=Depends(conexion)):
    return {"pendientes": pendientes.listar(conn, estado), "discrepancias": pendientes.discrepancias(conn)}


@app.post("/api/jurisprudencia/pendientes")
def anotar_pendientes(datos: dict, conn=Depends(conexion)):
    """Una o varias sentencias: {"pendientes": [{"proceso", "causal", "fuente_hallazgo", "resultado_externo", "nota"}]}."""
    try:
        return {"nuevos": pendientes.anotar(conn, datos["pendientes"], USUARIO)}
    except (ValueError, KeyError) as e:
        raise HTTPException(400, f"no se pudo anotar: {e}")


@app.post("/api/jurisprudencia/pendientes/{pendiente_id}/descartar")
def descartar_pendiente(pendiente_id: int, datos: dict | None = None, conn=Depends(conexion)):
    pendientes.descartar(conn, pendiente_id, USUARIO, (datos or {}).get("nota"))
    return {"ok": True}


@app.post("/api/jurisprudencia/bandeja")
def procesar_bandeja(conn=Depends(conexion)):
    """Lee los PDF que haya en jurisprudencia/bandeja, los guarda con su huella y propone la ficha de cada uno."""
    return {"resultados": bandeja.procesar(conn, USUARIO)}


class Contraste(BaseModel):
    fuente: str
    campo: str = "resultado"
    valor_externo: str
    nota: str | None = None


@app.post("/api/precedentes/{precedente_id}/contraste")
def contrastar_precedente(precedente_id: int, c: Contraste, conn=Depends(conexion)):
    pendientes.contrastar(conn, precedente_id, c.fuente, c.campo, c.valor_externo, USUARIO, c.nota)
    return {"ok": True}


# --- Feriados por cantón -------------------------------------------------------------------------------------------
@app.get("/api/feriados")
def listar_feriados(anio: int | None = None, conn=Depends(conexion)):
    filtro, args = ("where extract(year from fecha) = %s", (anio,)) if anio else ("", ())
    filas = conn.execute(f"select fecha, ambito, descripcion from feriado {filtro} order by fecha, ambito", args).fetchall()
    criterio = conn.execute("select valor, descripcion, validado_por, validado_en from criterio "
                            "where codigo = 'FERIADOS_LOCALES_SUSPENDEN_PLAZOS'").fetchone()
    return {"feriados": [dict(zip(("fecha", "ambito", "descripcion"), f)) for f in filas],
            "criterio_locales": dict(zip(("valor", "descripcion", "validado_por", "validado_en"), criterio)) if criterio else None}


class Feriado(BaseModel):
    fecha: date
    ambito: str = "NACIONAL"
    descripcion: str


@app.post("/api/feriados")
def agregar_feriado(f: Feriado, conn=Depends(conexion)):
    """Agrega un feriado (nacional o de un cantón) y recalcula los plazos afectados, con bitácora."""
    from ..plazos.recalcular import recalcular
    with conn.transaction():
        conn.execute("insert into feriado (fecha, ambito, descripcion) values (%s, %s, %s) on conflict do nothing",
                     (f.fecha, f.ambito.strip().upper(), f.descripcion))
        cronologia.bitacora(conn, "feriado", 0, f.ambito.upper(), None, f"{f.fecha} {f.descripcion}", USUARIO)
        cambios = recalcular(conn)
    return {"plazos_recalculados": len(cambios)}


@app.post("/api/feriados/actualizar")
def actualizar_feriados(conn=Depends(conexion)):
    """Botón «Actualizar hoy»: propone los feriados que faltan para los cantones de las causas abiertas."""
    from ..plazos import actualizar_feriados as af
    with conn.transaction():
        return af.actualizar(conn, USUARIO)


@app.get("/api/feriados/propuestas")
def propuestas_feriados(conn=Depends(conexion)):
    claves = ("id", "fecha", "ambito", "descripcion", "origen", "fuente", "estado", "revisado_por")
    return [dict(zip(claves, f)) for f in conn.execute(
        f"select {', '.join(claves)} from feriado_propuesto order by estado = 'PROPUESTO' desc, fecha").fetchall()]


@app.post("/api/feriados/propuestas/{propuesta_id}")
def resolver_propuesta(propuesta_id: int, datos: dict, conn=Depends(conexion)):
    from ..plazos import actualizar_feriados as af
    try:
        return {"plazos_recalculados": af.resolver(conn, propuesta_id, bool(datos.get("aceptar")), USUARIO)}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/expedientes/{expediente_id}/canton")
def fijar_canton(expediente_id: int, datos: dict, conn=Depends(conexion)):
    from ..plazos.recalcular import recalcular
    _expediente(conn, expediente_id)
    with conn.transaction():
        cronologia.fijar_canton(conn, expediente_id, datos.get("canton"), USUARIO)
        cambios = recalcular(conn)
    return {"plazos_recalculados": len(cambios)}


def _texto_rangos(rangos: list[tuple[int, int]]) -> str | None:
    return ",".join(str(a) if a == b else f"{a}-{b}" for a, b in rangos) or None


# --- Interfaz compilada (React). Debe ir al final: todo lo que no es /api lo atiende la web. -----------------------
WEB = Path(os.environ.get("TORRES_TDS_WEB", Path(__file__).resolve().parents[3] / "web" / "dist"))
if (WEB / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{ruta:path}", include_in_schema=False)
    def web(ruta: str):
        archivo = WEB / ruta
        return FileResponse(archivo if ruta and archivo.is_file() else WEB / "index.html")
