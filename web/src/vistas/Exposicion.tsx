import { useEffect, useState } from "react";
import { enviar, fecha, pedir, usd } from "../api";

type Fila = {
  id: number; casilla: string; concepto: string; causal: string; estado: string; postura: string | null;
  monto_en_juego: number; estimado: boolean; sugerida: string; fundamento_sugerido: string;
  calificacion: string | null; fundamento: string | null; calificado_por: string | null; calificado_en: string | null;
  situacion: "EN_JUEGO" | "ACEPTADA" | "SIN_MONTO";
};
type Exposicion = { glosas: Fila[]; en_juego: number; totales: Record<string, number> };

const NOMBRE: Record<string, string> = { PROBABLE: "Probable", POSIBLE: "Posible", REMOTA: "Remota" };
const NIVEL: Record<string, string> = { PROBABLE: "rojo", POSIBLE: "ambar", REMOTA: "verde" };

/** Exposición NIC 37 del expediente: cuánto está en juego por glosa y qué tan probable es perderlo. */
export default function Exposicion({ expediente }: { expediente: number }) {
  const [e, setE] = useState<Exposicion | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cargar = () => pedir<Exposicion>(`/api/expedientes/${expediente}/exposicion`).then(setE).catch((x) => setError(x.message));
  useEffect(() => { cargar(); }, [expediente]);

  async function calificar(g: Fila, calificacion: string) {
    if (!calificacion) return;
    const fundamento = window.prompt(`Fundamento de la calificación «${NOMBRE[calificacion]}» (opcional):`,
      calificacion === g.sugerida ? g.fundamento_sugerido : "") ?? null;
    try {
      await enviar(`/api/glosas/${g.id}/calificacion`, "POST", { calificacion, fundamento });
      cargar();
    } catch (x) { setError((x as Error).message); }
  }

  if (!e) return <p>{error ?? "Cargando…"}</p>;
  if (!e.glosas.length) return <p>La exposición aparece cuando el expediente tiene glosas.</p>;
  const t = e.totales;
  const enJuego = e.glosas.filter((g) => g.situacion === "EN_JUEGO");
  const otras = e.glosas.filter((g) => g.situacion !== "EN_JUEGO");

  return (
    <>
      <section className="kpis">
        <div className="kpi rojo"><span>Probable (se provisiona)</span><b>{usd(t.PROBABLE)}</b></div>
        <div className="kpi ambar"><span>Posible (se revela)</span><b>{usd(t.POSIBLE)}</b></div>
        <div className="kpi verde"><span>Remota</span><b>{usd(t.REMOTA)}</b></div>
        <div className="kpi"><span>Sin calificar</span><b>{usd(t.SIN_CALIFICAR)}</b>
          <small>{enJuego.filter((g) => !g.calificacion).length} glosas por calificar</small></div>
      </section>
      <p className="sub nota-expo">Base glosada en juego: <b>USD {usd(e.en_juego)}</b>
        {t.ESTIMADO > 0 && <> (incluye {usd(t.ESTIMADO)} estimados con el acta borrador porque el valor final no consta)</>}.
        {t.ACEPTADO > 0 && <> Aceptado por la firma: USD {usd(t.ACEPTADO)}, ya no es contingencia.</>}{" "}
        Son bases imponibles, no impuesto: el impuesto, los intereses y el recargo dependen de la tarifa del contribuyente.</p>
      {error && <p className="aviso">{error}</p>}

      <div className="tabla">
        <table>
          <thead><tr><th>Casilla</th><th>Concepto</th><th>Causal</th><th className="num">En juego</th>
            <th>Sugerencia (jurisprudencia)</th><th>Calificación del abogado</th></tr></thead>
          <tbody>
            {enJuego.map((g) => (
              <tr key={g.id}>
                <td>{g.casilla}</td><td>{g.concepto}</td><td>{g.causal}</td>
                <td className="num">{usd(g.monto_en_juego)}{g.estimado && <small className="tenue"> (borrador)</small>}</td>
                <td><span className={`estado nic ${NIVEL[g.sugerida]}`}>{NOMBRE[g.sugerida]}</span>
                  <small className="tenue bloque">{g.fundamento_sugerido}</small></td>
                <td>
                  <select className={`estado nic ${g.calificacion ? NIVEL[g.calificacion] : ""}`} value={g.calificacion ?? ""}
                    onChange={(ev) => calificar(g, ev.target.value)}>
                    <option value="">— por calificar —</option>
                    {Object.entries(NOMBRE).map(([k, n]) => <option key={k} value={k}>{n}</option>)}
                  </select>
                  {g.calificado_por && <small className="tenue bloque">{g.calificado_por}, {fecha(g.calificado_en)}
                    {g.fundamento && ` · ${g.fundamento}`}</small>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {otras.length > 0 && (
        <details className="otras">
          <summary>{otras.length} glosas sin monto en juego (desvanecidas, reclasificaciones o aceptadas)</summary>
          <ul>{otras.map((g) => <li key={g.id}>{g.casilla} · {g.concepto} — {g.situacion === "ACEPTADA"
            ? `aceptada (USD ${usd(g.monto_en_juego)})` : "sin monto en juego"}</li>)}</ul>
        </details>
      )}
    </>
  );
}
