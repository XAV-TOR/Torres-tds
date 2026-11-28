import { useEffect, useState } from "react";
import { Fragment } from "react";
import { FileSpreadsheet } from "lucide-react";
import { pedir, usd } from "../api";
import Sugeridos, { Hallazgo } from "./Sugeridos";

type Glosa = {
  id: number; casilla: string; seccion: string; concepto: string; causal: string; afecta: string;
  valor_borrador: number | null; valor_final: number | null; estado: string; postura: string | null;
};

const ESTADO: Record<string, string> = {
  RATIFICADA: "Ratificada", REDUCIDA: "Reducida", DESVANECIDA: "Desvanecida", POR_CONFIRMAR: "Por confirmar",
  RECLASIFICACION: "Reclasificación", SIN_BORRADOR: "Sin borrador cargado",
};

type PorCausal = { causal: string; favorables: number; desfavorables: number; obligatorios_favorables: number;
  obligatorios_desfavorables: number };

/** Lo que dice la jurisprudencia sobre la causal de la glosa: a favor, en contra y si hay precedente obligatorio. */
function Jurisprudencia({ c }: { c?: PorCausal }) {
  if (!c) return <span className="tenue">sin precedentes</span>;
  const oblig = c.obligatorios_favorables + c.obligatorios_desfavorables;
  return (
    <span title="A favor / en contra del contribuyente, en precedentes vigentes">
      <span className="a-favor">{c.favorables} a favor</span> · <span className="en-contra">{c.desfavorables} en contra</span>
      {oblig > 0 && <b className="obligatorio"> · obligatorio {c.obligatorios_favorables ? "a favor" : "en contra"}</b>}
    </span>
  );
}

export default function Glosas({ expediente }: { expediente: number }) {
  const [glosas, setGlosas] = useState<Glosa[]>([]);
  const [causales, setCausales] = useState<Record<string, PorCausal>>({});
  const [abierta, setAbierta] = useState<number | null>(null);
  const [sugeridos, setSugeridos] = useState<Hallazgo[] | null>(null);
  const abrir = (id: number) => {
    if (abierta === id) { setAbierta(null); return; }
    setAbierta(id); setSugeridos(null);
    pedir<{ precedentes: Hallazgo[] }>(`/api/glosas/${id}/precedentes`).then((d) => setSugeridos(d.precedentes));
  };
  useEffect(() => {
    pedir<Glosa[]>(`/api/expedientes/${expediente}/glosas`).then(setGlosas);
    pedir<{ por_causal: PorCausal[] }>("/api/precedentes")
      .then((d) => setCausales(Object.fromEntries(d.por_causal.map((c) => [c.causal, c]))));
  }, [expediente]);
  return (
    <section>
      <div className="encabezado">
        <h2>Glosas</h2>
        {glosas.length > 0 && <a className="boton" href={`/api/expedientes/${expediente}/glosas.xlsx`}>
          <FileSpreadsheet size={16} /> Descargar Excel</a>}
      </div>
      {!glosas.length && <p>Las glosas aparecen cuando se registra el acta borrador.</p>}
      {glosas.length > 0 && (
        <div className="tabla">
          <table>
            <thead><tr><th>Casilla</th><th>Sección</th><th>Concepto</th><th>Causal</th><th className="num">Borrador</th>
              <th className="num">Acta final</th><th className="num">Desvanecido</th><th>Estado</th><th>Jurisprudencia</th></tr></thead>
            <tbody>
              {glosas.map((g) => (
                <Fragment key={g.id}>
                <tr>
                  <td>{g.casilla}</td><td>{g.seccion}</td><td>{g.concepto}</td><td>{g.causal}</td>
                  <td className="num">{usd(g.valor_borrador)}</td><td className="num">{usd(g.valor_final)}</td>
                  <td className="num">{g.valor_final === null || g.valor_borrador === null ? "—" : usd(g.valor_borrador - g.valor_final)}</td>
                  <td><span className={`estado ${g.estado.toLowerCase()}`}>{ESTADO[g.estado] ?? g.estado}</span></td>
                  <td><Jurisprudencia c={causales[g.causal]} />{" "}
                    <button className="boton secundario" onClick={() => abrir(g.id)}>{abierta === g.id ? "Cerrar" : "Ver precedentes"}</button></td>
                </tr>
                {abierta === g.id && (
                  <tr><td colSpan={9}>
                    {sugeridos === null ? <p>Buscando…</p> :
                      <Sugeridos lista={sugeridos} vacio="No hay precedentes que coincidan con esta glosa todavía." />}
                  </td></tr>
                )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
