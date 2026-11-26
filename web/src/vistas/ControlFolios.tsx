import { useState } from "react";
import { pedir } from "../api";

type Folios = {
  sha256: string; resumen: string; paginas_pdf: number; paginas_unicas: number; total_declarado: number | null;
  faltantes: { desde: number; hasta: number }[]; duplicadas: { pagina_pdf: number; repite: number }[];
  por_verificar: { pagina_pdf: number; desde: number; hasta: number }[];
};

export default function ControlFolios() {
  const [resultado, setResultado] = useState<Folios | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function revisar(archivo: File) {
    setLeyendo(true); setError(null); setResultado(null);
    const datos = new FormData();
    datos.append("archivo", archivo);
    try {
      setResultado(await pedir<Folios>("/api/documentos/folios", { method: "POST", body: datos }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLeyendo(false);
    }
  }

  return (
    <section className="tarjeta">
      <h2>Control de folios</h2>
      <p>Sube el PDF escaneado de un acta: el sistema lee «Página X de N» en cada hoja y te dice qué falta y qué se repite.</p>
      <input type="file" accept="application/pdf" disabled={leyendo}
        onChange={(e) => e.target.files?.[0] && revisar(e.target.files[0])} />
      {leyendo && <p>Leyendo páginas… (un acta de 300 páginas toma varios minutos)</p>}
      {error && <p className="aviso">{error}</p>}
      {resultado && (
        <div className="folios">
          <p><b>{resultado.resumen}</b></p>
          {resultado.faltantes.length > 0 &&
            <p>Faltan: {resultado.faltantes.map((f) => f.desde === f.hasta ? f.desde : `${f.desde}–${f.hasta}`).join(", ")}</p>}
          {resultado.duplicadas.length > 0 &&
            <p>Duplicadas (página del PDF → repite a): {resultado.duplicadas.map((d) => `${d.pagina_pdf}→${d.repite}`).join(", ")}</p>}
          {resultado.por_verificar.length > 0 &&
            <p className="aviso">Verificar a mano: {resultado.por_verificar
              .map((d) => `PDF ${d.pagina_pdf} (entre ${d.desde} y ${d.hasta})`).join(", ")}</p>}
          <small>Huella SHA-256: {resultado.sha256}</small>
        </div>
      )}
    </section>
  );
}
