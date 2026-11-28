import { fecha } from "../api";

export type Hallazgo = {
  id: number; proceso: string; instancia: string; organo: string; fecha: string; resultado: string; regla: string;
  tipo: string; vigente: boolean; causales: string | null; estado_causa: string | null; relevancia: number; fragmento: string; motivo?: string;
};

const RESULTADO: Record<string, string> = { FAVORABLE: "Favorable", DESFAVORABLE: "Desfavorable", PARCIAL: "Parcial" };
const CORTA: Record<string, string> = { TRIBUNAL_DISTRITAL: "TDCT", CORTE_NACIONAL: "CNJ", CORTE_CONSTITUCIONAL: "CC" };
const MOTIVO: Record<string, [string, string]> = {
  CAUSAL: ["Misma causal", "etiqueta obligatorio"], TEMA: ["Mismo tema", "etiqueta"], PALABRAS: ["Solo palabras en común", "etiqueta derogado"],
};
const color = (r: string) => r === "FAVORABLE" ? "desvanecida" : r === "DESFAVORABLE" ? "ratificada" : "por_confirmar";

/** Lista de precedentes encontrados, con la parte del texto donde coinciden las palabras (entre « »). */
export default function Sugeridos({ lista, vacio }: { lista: Hallazgo[]; vacio: string }) {
  if (!lista.length) return <p className="tenue">{vacio}</p>;
  return (
    <ul className="hallazgos">
      {lista.map((h) => (
        <li key={h.id} className="tarjeta">
          <div className="cabecera">
            {h.tipo === "PRECEDENTE_OBLIGATORIO" && <span className="etiqueta obligatorio">Obligatorio</span>}
            {!h.vigente && <span className="etiqueta derogado">Sin efecto</span>}
            {h.motivo && <span className={MOTIVO[h.motivo][1]} title="Por qué aparece">{MOTIVO[h.motivo][0]}</span>}
            <b>{h.proceso}</b> <small>· {CORTA[h.instancia]} · {fecha(h.fecha)}
              {h.estado_causa && ["EN_TRIBUNAL", "EN_CASACION", "EN_CORTE_CONSTITUCIONAL"].includes(h.estado_causa) && " · no firme"}</small>
            <span className={`estado ${color(h.resultado)}`}>{RESULTADO[h.resultado] ?? h.resultado}</span>
          </div>
          <p>{h.fragmento}</p>
          {h.causales && <small className="tenue">Causales: {h.causales}</small>}
        </li>
      ))}
    </ul>
  );
}
