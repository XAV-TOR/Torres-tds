import { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import { Alerta, fecha, pedir, usd } from "../api";
import Alertas from "./Alertas";

type Ficha = {
  id: number; ruc: string; razon_social: string;
  expedientes: { id: number; impuesto: string; ejercicio: number; administracion: string | null; estado: string;
    glosado_final: number | null;
    ultimo: { tipo: string; numero: string | null; asunto: string | null; fecha: string | null } | null }[];
  representantes: { nombre: string; identificacion: string | null; desde: string | null; hasta: string | null }[];
  contrapartes: { nombre: string; relacion: string; fuente: string | null }[];
  caducidades: { impuesto: string; ejercicio: number; presentada: string; caduca: string; estado: string;
    base_legal: string; serial: string | null }[];
  alertas: Alerta[];
};

const ESTADO_CADUCIDAD: Record<string, string> = {
  ABIERTA: "El SRI aún puede determinar", INTERRUMPIDA: "Hay orden de determinación", CADUCADA: "Facultad caducada",
};

/** Ficha del patrocinado: la empresa arriba, sus expedientes como carpetas, y lo que hay que vigilar. */
export default function Patrocinado({ id, abrirExpediente, abrirReporte }:
  { id: number; abrirExpediente: (id: number) => void; abrirReporte: () => void }) {
  const [f, setF] = useState<Ficha | null>(null);
  useEffect(() => { pedir<Ficha>(`/api/patrocinados/${id}`).then(setF); }, [id]);
  if (!f) return <p>Cargando…</p>;
  const vigente = f.representantes.find((r) => !r.hasta);

  return (
    <>
      <div className="encabezado">
        <h1>{f.razon_social}</h1>
        <button className="boton" onClick={abrirReporte}><FileText size={16} /> Reporte de una página</button>
      </div>
      <p className="sub">RUC {f.ruc}{vigente && ` · Representante legal: ${vigente.nombre}`}</p>

      <section>
        <h2>Alertas</h2>
        <Alertas alertas={f.alertas} abrir={(a) => a.expediente_id && abrirExpediente(a.expediente_id)} />
      </section>

      <section>
        <h2>Expedientes</h2>
        <div className="tarjetas">
          {f.expedientes.map((e) => (
            <button key={e.id} className="tarjeta caso" onClick={() => abrirExpediente(e.id)}>
              <b>{e.impuesto} {e.ejercicio}</b>
              <small>{e.administracion ?? ""} · <span className={`estado ${e.estado.toLowerCase()}`}>{e.estado}</span></small>
              {e.ultimo && <div>Último: {e.ultimo.tipo} ({fecha(e.ultimo.fecha)})</div>}
              {e.glosado_final !== null && <div>Glosas en el acta final: USD {usd(e.glosado_final)}</div>}
            </button>
          ))}
        </div>
      </section>

      <section>
        <h2>Caducidad de la facultad determinadora</h2>
        <div className="tabla">
          <table>
            <thead><tr><th>Ejercicio</th><th>Declaración</th><th>Presentada</th><th>Caduca</th><th>Situación</th></tr></thead>
            <tbody>
              {f.caducidades.map((c) => (
                <tr key={`${c.impuesto}${c.ejercicio}`}>
                  <td>{c.impuesto} {c.ejercicio}</td><td>{c.serial ?? "—"}</td><td>{fecha(c.presentada)}</td>
                  <td>{fecha(c.caduca)}</td><td>{ESTADO_CADUCIDAD[c.estado] ?? c.estado}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <small>{f.caducidades[0]?.base_legal}. La notificación de la orden de determinación la interrumpe.</small>
      </section>

      {f.contrapartes.length > 0 && (
        <section>
          <h2>Contrapartes (control de conflicto de intereses)</h2>
          <ul className="tarjeta">
            {f.contrapartes.map((k) => <li key={k.nombre}><b>{k.nombre}</b>: {k.relacion}</li>)}
          </ul>
        </section>
      )}
    </>
  );
}
