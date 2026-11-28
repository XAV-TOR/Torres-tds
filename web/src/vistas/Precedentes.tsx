import { useEffect, useState } from "react";
import { enviar, fecha, pedir } from "../api";
import NuevaFicha from "./NuevaFicha";

type Precedente = {
  id: number; proceso: string; instancia: string; organo: string; ciudad: string | null; fecha: string;
  administracion: string; materia: string | null; resultado: string; regla: string; resumen: string | null;
  fuente: string; verificado_por: string | null; tipo: string; vigente: boolean; derogado_por: string | null;
  texto_oficial: string | null;
  causales: { causal: string; resultado: string; nota: string | null }[];
  contrastes: { fuente: string; campo: string; valor_externo: string; revisado_por: string; discrepa: boolean }[];
};
type PorCausal = { causal: string; favorables: number; desfavorables: number; parciales: number; total: number;
  obligatorios_favorables: number; obligatorios_desfavorables: number };

const RESULTADO: Record<string, string> = {
  FAVORABLE: "Favorable", DESFAVORABLE: "Desfavorable", PARCIAL: "Parcial", NO_RESUELTO: "No resuelto",
};
const INSTANCIA: Record<string, string> = {
  TRIBUNAL_DISTRITAL: "Tribunal distrital", CORTE_NACIONAL: "Corte Nacional", CORTE_CONSTITUCIONAL: "Corte Constitucional",
};

/** Base propia de precedentes: texto oficial de fuente pública y ficha con criterio Torres. */
export default function Precedentes() {
  const [datos, setDatos] = useState<{ precedentes: Precedente[]; por_causal: PorCausal[] } | null>(null);
  const [causal, setCausal] = useState<string | null>(null);
  const [nueva, setNueva] = useState(false);
  const cargar = () => pedir<typeof datos>(`/api/precedentes${causal ? `?causal=${encodeURIComponent(causal)}` : ""}`).then(setDatos);
  useEffect(() => { cargar(); }, [causal]);
  if (!datos) return <p>Cargando…</p>;

  return (
    <>
      <h1>Precedentes</h1>
      <p className="sub">El resultado se lee desde el contribuyente. Cada ficha la revisa un abogado antes de citarla.</p>
      {!nueva && <p><button className="boton" onClick={() => setNueva(true)}>+ Nueva ficha desde una sentencia</button></p>}
      {nueva && <NuevaFicha cancelar={() => setNueva(false)} listo={() => { setNueva(false); cargar(); }} />}
      <section>
        <h2>Cómo se ha resuelto cada causal</h2>
        <div className="tabla">
          <table>
            <thead><tr><th>Causal</th><th className="num">Favorables</th><th className="num">Desfavorables</th>
              <th className="num">Parciales</th><th>Precedente obligatorio</th><th></th></tr></thead>
            <tbody>
              {datos.por_causal.map((c) => (
                <tr key={c.causal} className={causal === c.causal ? "marcada" : ""}>
                  <td>{c.causal}</td><td className="num">{c.favorables}</td><td className="num">{c.desfavorables}</td>
                  <td className="num">{c.parciales}</td>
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
