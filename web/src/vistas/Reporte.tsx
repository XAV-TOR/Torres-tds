import { useEffect, useState } from "react";
import { Printer } from "lucide-react";
import { Alerta, fecha, pct, pedir, usd } from "../api";

type Caso = {
  id: number; caso: string; administracion: string | null; estado: string; glosas: number;
  ultimo: { tipo: string; fecha: string | null } | null;
  borrador: number; final: number; por_confirmar: number; desvanecido: number; porcentaje_desvanecido: number | null;
  probable: number | null; posible: number | null; remota: number | null; sin_calificar: number | null;
  aceptado: number | null; en_juego: number | null;
};
type Reporte = {
  patrocinado: { ruc: string; razon_social: string; representante: string | null };
  fecha: string; casos: Caso[]; total: Record<string, number>; alertas: Alerta[]; alertas_total: number;
  caducidades_abiertas: { impuesto: string; ejercicio: number; caduca: string }[];
};

/** Reporte de una página por patrocinado, listo para imprimir o guardar como PDF desde el navegador. */
export default function ReportePatrocinado({ id, volver }: { id: number; volver: () => void }) {
  const [r, setR] = useState<Reporte | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { pedir<Reporte>(`/api/patrocinados/${id}/reporte`).then(setR).catch((e) => setError(e.message)); }, [id]);
  if (!r) return <p>{error ?? "Preparando el reporte…"}</p>;
  const t = r.total;
  const conGlosas = r.casos.filter((c) => c.glosas > 0);

  return (
    <>
      <div className="no-imprimir encabezado">
        <button className="migas" onClick={volver}>← {r.patrocinado.razon_social}</button>
        <button className="boton" onClick={() => window.print()}><Printer size={16} /> Imprimir o guardar PDF</button>
      </div>
      <article className="reporte">
        <header>
          <img src="/brand/balanza.png" alt="" />
          <div>
            <small>Torres Business &amp; Law Firm · Defensa tributaria</small>
            <h1>{r.patrocinado.razon_social}</h1>
            <p>RUC {r.patrocinado.ruc}{r.patrocinado.representante && ` · ${r.patrocinado.representante}`} · Situación al {fecha(r.fecha)}</p>
          </div>
        </header>

        <section className="kpis">
          <div className="kpi"><span>Casos</span><b>{r.casos.length}</b>
            <small>{r.casos.filter((c) => !["CERRADO", "ARCHIVADO", "PAGADO", "GANADO"].includes(c.estado)).length} abiertos</small></div>
          <div className="kpi"><span>Glosado en actas borrador</span><b>{usd(t.borrador)}</b></div>
          <div className="kpi verde"><span>Desvanecido</span><b>{usd(t.desvanecido)}</b>
            <small>{t.borrador ? pct((t.desvanecido * 100) / t.borrador) : "—"} de lo glosado</small></div>
          <div className="kpi rojo"><span>Exposición probable</span><b>{usd(t.probable)}</b>
            <small>posible {usd(t.posible)} · remota {usd(t.remota)}</small></div>
        </section>

        <h2>Casos</h2>
        <table>
          <thead><tr><th>Caso</th><th>Situación</th><th className="num">Borrador</th><th className="num">Acta final</th>
            <th className="num">Desvanecido</th><th className="num">Probable</th><th className="num">Posible</th>
            <th className="num">Sin calificar</th></tr></thead>
          <tbody>
            {r.casos.map((c) => (
              <tr key={c.id}>
                <td><b>{c.caso}</b><small className="bloque">{c.administracion ?? ""}</small></td>
                <td>{c.ultimo ? `${c.ultimo.tipo}${c.ultimo.fecha ? ` (${fecha(c.ultimo.fecha)})` : ""}` : c.estado}</td>
                <td className="num">{c.glosas ? usd(c.borrador) : "—"}</td>
                <td className="num">{c.glosas ? usd(c.final) : "—"}{c.por_confirmar > 0 && <small className="bloque">estimado</small>}</td>
                <td className="num">{c.glosas ? `${usd(c.desvanecido)} (${pct(c.porcentaje_desvanecido)})` : "—"}</td>
                <td className="num">{c.glosas ? usd(c.probable) : "—"}</td>
                <td className="num">{c.glosas ? usd(c.posible) : "—"}</td>
                <td className="num">{c.glosas ? usd(c.sin_calificar) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {conGlosas.length > 0 && <p className="nota">Montos en USD de base imponible glosada (no impuesto). La exposición sigue
          la NIC 37: probable se provisiona, posible se revela y remota no se revela; la calificación es la del abogado a cargo.</p>}

        <div className="dos-columnas">
          <section>
            <h2>Plazos y pendientes</h2>
            {r.alertas.length === 0 ? <p>Sin plazos urgentes.</p> : (
              <ul>{r.alertas.map((a, i) => <li key={i}><b>{a.caso}</b>: {a.mensaje}{a.fecha && ` — ${fecha(a.fecha)}`}</li>)}</ul>)}
            {r.alertas_total > r.alertas.length && <small>y {r.alertas_total - r.alertas.length} avisos más en el sistema.</small>}
          </section>
          <section>
            <h2>Ejercicios que el SRI aún puede revisar</h2>
            {r.caducidades_abiertas.length === 0 ? <p>Ninguno con declaración registrada.</p> : (
              <ul>{r.caducidades_abiertas.map((c) => <li key={`${c.impuesto}${c.ejercicio}`}>
                {c.impuesto} {c.ejercicio}: hasta el {fecha(c.caduca)}</li>)}</ul>)}
          </section>
        </div>
        <footer>Documento confidencial preparado por Torres Business &amp; Law Firm S.A.S. para su patrocinado.</footer>
      </article>
    </>
  );
}
