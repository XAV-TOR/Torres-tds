"""Lista «Por conseguir», bandeja de sentencias y contraste con buscadores externos."""

from pathlib import Path

import io

from torres_tds.api.migrar import migrar
from torres_tds.jurisprudencia import bandeja, pendientes
from torres_tds.patrocinados import precedentes

SENTENCIA = (
    "REPÚBLICA DEL ECUADOR\nTRIBUNAL DISTRITAL DE LO CONTENCIOSO TRIBUTARIO CON SEDE EN EL CANTÓN CUENCA\n"
    "No. proceso: 01501202300088\nActor(es)/Ofendido(s): IMPORTRACKMAQ CIA. LTDA.\n"
    "Demandado(s): SERVICIO DE RENTAS INTERNAS\n"
    "Cuenca, lunes 31 de marzo del 2025, a las 15h20.\n" + "Antecedentes y motivación. " * 40 +
    "\nPor lo expuesto, ADMINISTRANDO JUSTICIA, se rechaza la demanda presentada por la compañía actora.\n"
)


def test_propone_datos_desde_el_texto():
    d = bandeja.proponer(SENTENCIA, "descarga.pdf")
    assert d["proceso"] == "01501-2023-00088"
    assert (d["instancia"], d["ciudad"], d["fecha"]) == ("TRIBUNAL_DISTRITAL", "Cuenca", "2025-03-31")
    assert d["administracion"] == "SRI" and d["actor"].startswith("IMPORTRACKMAQ")
    assert d["resultado_propuesto"] == "DESFAVORABLE"
    assert bandeja.proponer("... se acepta parcialmente la demanda ...")["resultado_propuesto"] == "PARCIAL"
    assert pendientes.normalizar_proceso("01501202300088") == "01501-2023-00088"


def test_bandeja_a_ficha_con_contraste(conn, tmp_path: Path, monkeypatch):
    migrar(conn, salida=io.StringIO())
    # el abogado lo vio en La Corte Dice, que lo marca como favorable
    assert pendientes.anotar(conn, [{"proceso": "01501202300088", "causal": "Pérdida por robo",
                                     "fuente_hallazgo": "LA_CORTE_DICE", "resultado_externo": "FAVORABLE"}], "xt") == 1
    (tmp_path / "bandeja").mkdir()
    (tmp_path / "bandeja" / "01501-2023-00088.pdf").write_bytes(b"%PDF-1.4 sentencia")
    (tmp_path / "bandeja" / "foto.pdf").write_bytes(b"%PDF-1.4 imagen")
    monkeypatch.setattr(bandeja.ro, "texto", lambda p: SENTENCIA if "00088" in p.name else "")
    r = {x["archivo"]: x for x in bandeja.procesar(conn, "xt", tmp_path)}
    assert r["01501-2023-00088.pdf"]["estado"] == "GUARDADA" and r["01501-2023-00088.pdf"]["anotada_antes"]
    assert r["foto.pdf"]["estado"] == "REVISAR" and (tmp_path / "bandeja/revisar/foto.motivo.txt").exists()
    assert (tmp_path / "sentencias/2023/01501-2023-00088.txt").exists()
    p = pendientes.listar(conn)[0]
    assert p["estado"] == "DESCARGADA" and p["huella"] and p["propuesta"]["fecha"] == "2025-03-31"

    # nuestra ficha dice desfavorable: choca con La Corte Dice
    precedentes.importar(conn, [{"proceso": "01501-2023-00088", "instancia": "TRIBUNAL_DISTRITAL",
                                 "organo": "TDCT", "fecha": "2025-03-31", "administracion": "SRI",
                                 "resultado": "DESFAVORABLE", "regla": "x", "fuente": "SATJE"}], "xt")
    p = pendientes.listar(conn)[0]
    assert p["estado"] == "FICHADA" and p["precedente_id"]
    ficha = precedentes.listar(conn)[0]
    assert ficha["contrastes"][0]["discrepa"] and len(pendientes.discrepancias(conn)) == 1
    precedentes.verificar(conn, ficha["id"], "xt")
    assert pendientes.listar(conn)[0]["estado"] == "VALIDADA"

    # el mismo archivo otra vez no se duplica
    (tmp_path / "bandeja" / "copia.pdf").write_bytes(b"%PDF-1.4 sentencia")
    assert bandeja.procesar(conn, "xt", tmp_path)[0]["estado"] == "REVISAR"
