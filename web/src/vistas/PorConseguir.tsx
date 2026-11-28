import { useEffect, useState } from "react";
import { enviar, fecha, pedir } from "../api";

type Pendiente = {
  id: number; proceso: string; causal: string | null; fuente_hallazgo: string; resultado_externo: string | null;
  nota: string | null; estado: string; archivo: string | null; huella: string | null; precedente_id: number | null;
  propuesta: { fecha: string | null; organo: string | null; administracion: string | null;
    resultado_propuesto: string | null; decision: string | null } | null;
  anotado_por: string; creado_en: string;
};
type Discrepancia = { id: number; proceso: string; fuente: string; campo: string; valor_externo: string;
  valor_propio: string; revisado_por: string };
type Resultado = { archivo: string; estado: string; proceso?: string; motivo?: string; resultado_propuesto?: string | null };

const FUENTE: Record<string, string> = {
  LA_CORTE_DICE: "La Corte Dice", LEXIS: "Lexis", SATJE: "SATJE", REGISTRO_OFICIAL: "Registro Oficial", CNJ: "CNJ",
  BANDEJA: "Bandeja", OTRA: "Otra",
};
const ESTADO: Record<string, [string, string]> = {
  PENDIENTE: ["Pendiente", "pendiente"], DESCARGADA: ["Descargada", "parcial"], FICHADA: ["Fichada", "abierto"],
  VALIDADA: ["Validada", "entregado"], DESCARTADA: ["Descartada", "por_verificar"],
};
const RESULTADO: Record<string, string> = { FAVORABLE: "Favorable", DESFAVORABLE: "Desfavorable", PARCIAL: "Parcial" };

/** Lista «Por conseguir»: lo que un buscador nos mostró, hasta tener el texto oficial y nuestra ficha validada. */
export default function PorConseguir() {
  const [datos, setDatos] = useState<{ pendientes: Pendiente[]; discrepancias: Discrepancia[] } | null>(null);
  const [f, setF] = useState<Record<string, string>>({ fuente_hallazgo: "LA_CORTE_DICE" });
  const [resultados, setResultados] = useState<Resultado[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cargar = () => pedir<typeof datos>("/api/jurisprudencia/pendientes").then(setDatos);
  useEffect(() => { cargar(); }, []);
  if (!datos) return <p>Cargando…</p>;

  async function anotar() {
    setError(null);
    try {
      await enviar("/api/jurisprudencia/pendientes", "POST", { pendientes: [f] });
      setF({ fuente_hallazgo: f.fuente_hallazgo, causal: f.causal ?? "" });
      cargar();
    } catch (e) { setError((e as Error).message); }
  }

  async function leerBandeja() {
    setError(null);
    try {
      const r = await enviar<{ resultados: Resultado[] }>("/api/jurisprudencia/bandeja", "POST", {});
      setResultados(r.resultados);
      cargar();
    } catch (e) { setError((e as Error).message); }
  }

  const cuenta = (e: string) => datos.pendientes.filter((p) => p.estado === e).length;

  return (
    <>
      <h1>Por conseguir</h1>
      <p className="sub">Del buscador se anota solo el número de proceso y su resultado. El texto se baja de la fuente
        oficial a la carpeta <code>jurisprudencia/bandeja</code>, nombrado con el número de proceso.</p>

      <div className="tarjetas">
        {Object.entries(ESTADO).slice(0, 4).map(([e, [nombre]]) => (
          <div key={e} className="tarjeta"><small>{nombre}</small><b>{cuenta(e)}</b></div>))}
        <div className="tarjeta"><small>Discrepancias</small><b className={datos.discrepancias.length ? "aviso" : ""}>
          {datos.discrepancias.length}</b></div>
      </div>

      {datos.discrepancias.length > 0 && (
        <section>
          <h2>Discrepancias con buscadores externos</h2>
          <p className="sub">Alguien se equivocó: relee la parte resolutiva y corrige la ficha o anota por qué la fuente externa está mal.</p>
          <div className="tabla"><table>
            <thead><tr><th>Proceso</th><th>Dato</th><th>Según la fuente</th><th>Nuestra ficha</th><th>Anotado por</th></tr></thead>
            <tbody>{datos.discrepancias.map((d) => (
              <tr key={d.id}><td>{d.proceso}</td><td>{d.campo}</td>
                <td>{FUENTE[d.fuente] ?? d.fuente}: {RESULTADO[d.valor_externo] ?? d.valor_externo}</td>
                <td>{RESULTADO[d.valor_propio] ?? d.valor_propio}</td><td>{d.revisado_por}</td></tr>))}
            </tbody></table></div>
        </section>
      )}

      <section>
        <h2>Anotar una sentencia</h2>
        <div className="formulario">
          <label>Número de proceso<input value={f.proceso ?? ""} placeholder="01501-2023-00088"
            onChange={(e) => setF({ ...f, proceso: e.target.value })} /></label>
          <label>Causal<input value={f.causal ?? ""} placeholder="Gastos no deducibles"
            onChange={(e) => setF({ ...f, causal: e.target.value })} /></label>
          <label>Dónde la viste<select value={f.fuente_hallazgo} onChange={(e) => setF({ ...f, fuente_hallazgo: e.target.value })}>
            {Object.entries(FUENTE).filter(([k]) => k !== "BANDEJA").map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></label>
          <label>Resultado según esa fuente<select value={f.resultado_externo ?? ""}
            onChange={(e) => setF({ ...f, resultado_externo: e.target.value })}>
            <option value="">— no lo dice —</option>
            {Object.entries(RESULTADO).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select></label>
          <label className="ancho">Nota<input value={f.nota ?? ""} placeholder="por qué sirve, a qué caso apunta"
            onChange={(e) => setF({ ...f, nota: e.target.value })} /></label>
        </div>
        <p><button className="boton" disabled={!f.proceso} onClick={anotar}>Anotar</button>{" "}
          <button className="boton secundario" onClick={leerBandeja}>Leer la bandeja</button>
          {error && <span className="aviso"> {error}</span>}</p>
        {resultados && (
          <ul>{resultados.length === 0 ? <li>La bandeja está vacía.</li> : resultados.map((r) => (
            <li key={r.archivo}><b>{r.archivo}</b>: {r.estado === "GUARDADA"
              ? `guardada como ${r.proceso}${r.resultado_propuesto ? ` (lectura: ${RESULTADO[r.resultado_propuesto]})` : ""}`
              : <span className="aviso">a revisar: {r.motivo}</span>}</li>))}</ul>
        )}
      </section>

      <section>
        <h2>La lista</h2>
        <div className="tabla"><table>
          <thead><tr><th>Proceso</th><th>Causal</th><th>Dónde se vio</th><th>Resultado según la fuente</th>
            <th>Lectura del PDF</th><th>Estado</th><th>Anotada</th><th></th></tr></thead>
          <tbody>{datos.pendientes.map((p) => (
            <tr key={p.id}>
              <td>{p.proceso}{p.nota && <><br /><small>{p.nota}</small></>}</td>
              <td>{p.causal ?? "—"}</td><td>{FUENTE[p.fuente_hallazgo]}</td>
              <td>{p.resultado_externo ? RESULTADO[p.resultado_externo] : "—"}</td>
              <td>{p.propuesta ? <>{p.propuesta.resultado_propuesto ? RESULTADO[p.propuesta.resultado_propuesto] : p.propuesta.decision ?? "sin leer"}
                {p.propuesta.fecha && <><br /><small>{fecha(p.propuesta.fecha)}</small></>}</> : "—"}</td>
              <td><span className={`estado ${ESTADO[p.estado][1]}`}>{ESTADO[p.estado][0]}</span></td>
              <td><small>{fecha(p.creado_en)} · {p.anotado_por}</small></td>
              <td>{p.estado === "PENDIENTE" && <button className="boton secundario"
                onClick={() => enviar(`/api/jurisprudencia/pendientes/${p.id}/descartar`, "POST", {}).then(cargar)}>Descartar</button>}</td>
            </tr>))}
          </tbody></table></div>
      </section>
    </>
  );
}
