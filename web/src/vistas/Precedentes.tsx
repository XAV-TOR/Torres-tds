import { useEffect, useState } from "react";
import { enviar, fecha, pedir } from "../api";
import NuevaFicha from "./NuevaFicha";
import Sugeridos, { Hallazgo } from "./Sugeridos";

type Precedente = {
  id: number; proceso: string; instancia: string; organo: string; ciudad: string | null; fecha: string;
  administracion: string; materia: string | null; resultado: string; regla: string; resumen: string | null;
  fuente: string; verificado_por: string | null; tipo: string; vigente: boolean; derogado_por: string | null;
  texto_oficial: string | null;
  causales: { causal: string; resultado: string; nota: string | null }[];
  contrastes: { fuente: string; campo: string; valor_externo: string; revisado_por: string; discrepa: boolean }[];
  causa_id: number | null; juez_ponente: string | null; otros_jueces: string | null; voto_salvado: boolean | null;
  causal_casacion: number | null; criterios: { texto: string; seccion?: string }[];
  jurisprudencia_citada: { proceso: string; organo?: string; fecha?: string }[];
};
type Causa = { id: number; numero: string; actor: string | null; administracion: string | null; materia: string | null;
  tipo_accion: string | null; cuantia: number | null; objeto: string | null; actos_impugnados: string | null;
  estado: string; decision_final: string | null; firme: boolean;
  instancias: { id: number; instancia: string; organo: string; fecha: string; resultado: string }[] };

const ESTADO_CAUSA: Record<string, string> = {
  SIN_DATO: "Sin dato", EN_TRIBUNAL: "En tribunal", EN_CASACION: "En casación", EN_CORTE_CONSTITUCIONAL: "En Corte Constitucional",
  CONCLUIDA: "Concluida", ARCHIVADA: "Archivada",
};
const ACCION: Record<string, string> = {
  IMPUGNACION: "Impugnación", DIRECTA: "Acción directa", ESPECIAL: "Acción especial", EXCEPCIONES: "Excepciones a la coactiva",
  PAGO_INDEBIDO: "Pago indebido", OTRA: "Otra",
};
const CORTA: Record<string, string> = { TRIBUNAL_DISTRITAL: "TDCT", CORTE_NACIONAL: "CNJ", CORTE_CONSTITUCIONAL: "CC" };
const color = (r: string | null) => r === "FAVORABLE" ? "desvanecida" : r === "DESFAVORABLE" ? "ratificada" : "por_confirmar";
type PorCausal = { causal: string; favorables: number; desfavorables: number; parciales: number; total: number; no_firmes: number;
  obligatorios_favorables: number; obligatorios_desfavorables: number };

const RESULTADO: Record<string, string> = {
  FAVORABLE: "Favorable", DESFAVORABLE: "Desfavorable", PARCIAL: "Parcial", NO_RESUELTO: "No resuelto",
};
const INSTANCIA: Record<string, string> = {
  TRIBUNAL_DISTRITAL: "Tribunal distrital", CORTE_NACIONAL: "Corte Nacional", CORTE_CONSTITUCIONAL: "Corte Constitucional",
};

/** Base propia de precedentes: texto oficial de fuente pública y ficha con criterio Torres. */
export default function Precedentes() {
  const [datos, setDatos] = useState<{ precedentes: Precedente[]; por_causal: PorCausal[]; causas: Causa[] } | null>(null);
  const [causal, setCausal] = useState<string | null>(null);
  const [nueva, setNueva] = useState(false);
  const [q, setQ] = useState("");
  const [hallados, setHallados] = useState<Hallazgo[] | null>(null);
  const buscar = () => q.trim()
    ? pedir<{ resultados: Hallazgo[] }>(`/api/buscar?q=${encodeURIComponent(q)}`).then((d) => setHallados(d.resultados))
    : setHallados(null);
  const cargar = () => pedir<typeof datos>(`/api/precedentes${causal ? `?causal=${encodeURIComponent(causal)}` : ""}`).then(setDatos);
  useEffect(() => { cargar(); }, [causal]);
  if (!datos) return <p>Cargando…</p>;

  return (
    <>
      <h1>Precedentes</h1>
      <p className="sub">El resultado se lee desde el contribuyente. Cada causa cuenta una vez, con la decisión de su última
        instancia. Cada ficha la revisa un abogado antes de citarla.</p>
      <section>
        <div className="buscador">
          <input value={q} placeholder='Buscar en las fichas: bancarización, gastos de viaje, "pago indebido" -aduana…'
            onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && buscar()} />
          <button className="boton" onClick={buscar}>Buscar</button>
          {hallados && <button className="boton secundario" onClick={() => { setQ(""); setHallados(null); }}>Limpiar</button>}
        </div>
        {hallados && <Sugeridos lista={hallados} vacio="Nada coincide con esas palabras." />}
      </section>
      {!nueva && <p><button className="boton" onClick={() => setNueva(true)}>+ Nueva ficha desde una sentencia</button></p>}
      {nueva && <NuevaFicha cancelar={() => setNueva(false)} listo={() => { setNueva(false); cargar(); }} />}
      <section>
        <h2>Cómo se ha resuelto cada causal</h2>
        <div className="tabla">
          <table>
            <thead><tr><th>Causal</th><th className="num">Favorables</th><th className="num">Desfavorables</th>
              <th className="num">Parciales</th><th className="num" title="Causas que siguen en trámite">No firmes</th>
              <th>Precedente obligatorio</th><th></th></tr></thead>
            <tbody>
              {datos.por_causal.map((c) => (
                <tr key={c.causal} className={causal === c.causal ? "marcada" : ""}>
                  <td>{c.causal}</td><td className="num">{c.favorables}</td><td className="num">{c.desfavorables}</td>
                  <td className="num">{c.parciales}</td><td className="num">{c.no_firmes || ""}</td>
                  <td>{c.obligatorios_favorables > 0 && <span className="estado desvanecida">a favor</span>}{" "}
                    {c.obligatorios_desfavorables > 0 && <span className="estado ratificada">en contra</span>}</td>
                  <td><button className="boton secundario" onClick={() => setCausal(causal === c.causal ? null : c.causal)}>
                    {causal === c.causal ? "Ver todos" : "Filtrar"}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section>
        <h2>Causas</h2>
        <div className="tabla"><table>
          <thead><tr><th>Causa</th><th>Instancias</th><th>Decisión que manda</th><th>Estado</th><th>Acción · cuantía</th></tr></thead>
          <tbody>{datos.causas.map((c) => (
            <tr key={c.id}>
              <td><b>{c.numero}</b><br /><small>{c.actor ?? "—"} vs. {c.administracion ?? "—"}</small>
                {c.objeto && <><br /><small>{c.objeto}</small></>}</td>
              <td>{c.instancias.map((i, n) => (
                <span key={i.id}>{n > 0 && " → "}<span className={`estado ${color(i.resultado)}`} title={`${i.organo} · ${fecha(i.fecha)}`}>
                  {CORTA[i.instancia]}</span></span>))}</td>
              <td>{c.decision_final && <span className={`estado ${color(c.decision_final)}`}>{RESULTADO[c.decision_final]}</span>}
                {" "}<small>{c.firme ? "firme" : ""}</small></td>
              <td><select value={c.estado} onChange={(e) => enviar(`/api/causas/${c.id}`, "POST", { estado: e.target.value }).then(cargar)}>
                {Object.entries(ESTADO_CAUSA).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></td>
              <td><small>{c.tipo_accion ? ACCION[c.tipo_accion] : "—"}{c.cuantia !== null && ` · USD ${c.cuantia.toLocaleString("es-EC", { minimumFractionDigits: 2 })}`}</small></td>
            </tr>))}
          </tbody></table></div>
      </section>
      <section>
        <h2>{causal ? `Precedentes sobre «${causal}»` : "Todos los precedentes"}</h2>
        {datos.precedentes.map((p) => (
          <article key={p.id} className="tarjeta precedente">
            <div className="cabecera">
              {p.tipo === "PRECEDENTE_OBLIGATORIO" && <span className="etiqueta obligatorio">Obligatorio</span>}
              {!p.vigente && <span className="etiqueta derogado">Sin efecto{p.derogado_por ? `: ${p.derogado_por}` : ""}</span>}
              <b>{p.proceso}</b> · {INSTANCIA[p.instancia]} · {p.organo}{p.ciudad && ` (${p.ciudad})`} · {fecha(p.fecha)}
              <span className={`estado ${p.resultado === "FAVORABLE" ? "desvanecida" : p.resultado === "DESFAVORABLE" ? "ratificada" : "por_confirmar"}`}>
                {RESULTADO[p.resultado]}</span>
            </div>
            <small>{p.administracion}{p.materia && ` · ${p.materia}`}</small>
            <p><b>Regla:</b> {p.regla}</p>
            {(p.juez_ponente || p.causal_casacion || p.voto_salvado) && <small>
              {p.juez_ponente && <>Ponente: {p.juez_ponente}{p.otros_jueces && ` · ${p.otros_jueces}`}</>}
              {p.causal_casacion && <> · Caso {p.causal_casacion} del art. 268 COGEP</>}
              {p.voto_salvado && <> · <b>con voto salvado</b></>}</small>}
            {p.criterios.length > 0 && <ul>{p.criterios.map((c, n) => (
              <li key={n}>«{c.texto}»{c.seccion && <small> (sección {c.seccion})</small>}</li>))}</ul>}
            {p.jurisprudencia_citada.length > 0 && <small>Cita: {p.jurisprudencia_citada.map((j) => j.proceso).join(" · ")}</small>}
            {p.texto_oficial && <blockquote>{p.texto_oficial}</blockquote>}
            {p.resumen && <p>{p.resumen}</p>}
            <div className="causales">{p.causales.map((c) => (
              <span key={c.causal} className="etiqueta" title={c.nota ?? ""}>{c.causal}: {RESULTADO[c.resultado]}</span>))}</div>
            {p.contrastes.length > 0 && <div className="causales">{p.contrastes.map((c) => (
              <span key={c.fuente + c.campo} className={`etiqueta ${c.discrepa ? "derogado" : ""}`}
                title={`Anotado por ${c.revisado_por}`}>
                {c.discrepa ? "Discrepa" : "Coincide"} con {c.fuente === "LA_CORTE_DICE" ? "La Corte Dice" : c.fuente === "LEXIS" ? "Lexis" : c.fuente}
                {c.discrepa && `: ${RESULTADO[c.valor_externo] ?? c.valor_externo}`}</span>))}</div>}
            <small>Fuente: {p.fuente.startsWith("http") ? <a href={p.fuente} target="_blank" rel="noreferrer">texto oficial</a> : p.fuente} · {p.verificado_por ? `Revisada por ${p.verificado_por}` :
              <button className="boton secundario" onClick={() => enviar(`/api/precedentes/${p.id}/verificar`, "POST", {}).then(cargar)}>
                Marcar ficha como revisada</button>}</small>
          </article>
        ))}
      </section>
    </>
  );
}
