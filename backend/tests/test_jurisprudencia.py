"""Lectura de ediciones jurídicas: separa cada sentencia por su número de juicio."""

from torres_tds.jurisprudencia.registro_oficial import es_tributaria, separar

EDICION = (
    "Edición Jurídica Nº 107 - Registro Oficial\nSUMARIO\nCORTE NACIONAL DE JUSTICIA\n"
    "SALA ESPECIALIZADA DE LO CONTENCIOSO TRIBUTARIO\n\f"
    "Juicio No. 09501202300377\nJUEZ PONENTE: GUSTAVO ADOLFO DURANGO VELA, JUEZ NACIONAL\n"
    "Recurso del SERVICIO DE RENTAS INTERNAS contra la sentencia... Por lo expuesto, se resuelve no casar la sentencia.\n\f"
    "Juicio No. 09501-2019-00392\nJUEZ PONENTE: JOSE SUING NAGUA, JUEZ NACIONAL\n"
    "Recurso del Servicio Nacional de Aduana del Ecuador ... se resuelve casar la sentencia.\n"
)


def test_separa_sentencias_y_datos_basicos():
    assert es_tributaria(EDICION)
    s = separar(EDICION, "EJ_107")
    assert [x.proceso for x in s] == ["09501-2023-00377", "09501-2019-00392"]
    assert (s[0].administracion, s[1].administracion) == ("SRI", "SENAE")
    assert s[0].decision == "no casar" and s[1].decision.startswith("casar")
    assert s[0].pagina_pdf == 2 and s[0].ponente.startswith("GUSTAVO")
