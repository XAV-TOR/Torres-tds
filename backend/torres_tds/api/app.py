"""API web de Torres TDS (FastAPI). Sirve también la interfaz compilada (web/dist) en la misma dirección.

    TORRES_TDS_DB=postgresql://... uvicorn torres_tds.api.app:app --reload
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..documentos import folios
from ..glosas import resumen as glosas_resumen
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
        """select e.id, c.ruc, c.razon_social, e.impuesto, e.ejercicio, e.via_procesal, e.estado
           from expediente e join cliente c on c.id = e.cliente_id order by e.id desc""").fetchall()
    claves = ("id", "ruc", "razon_social", "impuesto", "ejercicio", "via_procesal", "estado")
    return [dict(zip(claves, f)) for f in filas]


def _expediente(conn, expediente_id: int) -> None:
    if not conn.execute("select 1 from expediente where id = %s", (expediente_id,)).fetchone():
        raise HTTPException(404, "expediente no encontrado")


@app.get("/api/expedientes/{expediente_id}/glosas")
def glosas(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return glosas_resumen.glosas(conn, expediente_id)


@app.get("/api/expedientes/{expediente_id}/resumen")
def resumen(expediente_id: int, conn=Depends(conexion)):
    _expediente(conn, expediente_id)
    return glosas_resumen.resumen(conn, expediente_id)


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
        "por_verificar": [{"pagina_pdf": p, "desde": a, "hasta": b} for p, (a, b) in resultado.dudosas.items()],
    }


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
