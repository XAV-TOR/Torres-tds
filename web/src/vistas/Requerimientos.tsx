import { useEffect, useState } from "react";
import { enviar, pedir, usd } from "../api";

type Item = {
  id: number; requerimiento_id: number; requerimiento: string; numero: string; descripcion: string; casilla: string | null;
  monto_referencia: number | null; estado: string; entregado_en: number | null; tramite_entrega: string | null;
  responsable: string | null; observacion: string | null;
};
type Paso = { acto_id: number; etapa: string; origen: string; tramite: string | null; numero: string | null };

const ESTADOS: Record<string, string> = {
  POR_VERIFICAR: "Por verificar", PENDIENTE: "Pendiente", PARCIAL: "Parcial", ENTREGADO: "Entregado", NO_DISPONIBLE: "No disponible",
};

export default function Requerimientos({ expediente }: { expediente: number }) {
  const [items, setItems] = useState<Item[]>([]);
  const [escritos, setEscritos] = useState<Paso[]>([]);
  const [error, setError] = useState<string | null>(null);

  const cargar = () => Promise.all([
    pedir<Item[]>(`/api/expedientes/${expediente}/requerimientos`),
    pedir<Paso[]>(`/api/expedientes/${expediente}/cronologia`),
  ]).then(([i, c]) => { setItems(i); setEscritos(c.filter((p) => p.origen === "CONTRIBUYENTE")); }).catch((e) => setError(e.message));
  useEffect(() => { cargar(); }, [expediente]);

  async function cambiar(id: number, cambios: Partial<Item>) {
    try { await enviar(`/api/items/${id}`, "PATCH", cambios); cargar(); } catch (e) { setError((e as Error).message); }
  }

  const conteo = Object.keys(ESTADOS).map((k) => [k, items.filter((i) => i.estado === k).length] as const).filter(([, n]) => n);
  const grupos = [...new Set(items.map((i) => i.requerimiento))];

  return (
    <section>
      <h2>Requerimientos de información</h2>
      {error && <p className="aviso">{error}</p>}
      {!items.length && <p>Este expediente aún no tiene requerimientos con ítems registrados.</p>}
      {conteo.length > 0 && (
        <p className="conteo">{conteo.map(([k, n]) => <span key={k} className={`estado ${k.toLowerCase()}`}>{ESTADOS[k]}: {n}</span>)}</p>
      )}
      {grupos.map((g) => (
        <div key={g}>
          <h3 className="codigo">{g}</h3>
          <div className="tabla">
            <table>
              <thead><tr><th>Ítem</th><th>Qué pide el SRI</th><th>Casilla</th><th className="num">Valor declarado</th>
                <th>Estado</th><th>Entregado con</th><th>Responsable</th><th>Observación</th></tr></thead>
              <tbody>
                {items.filter((i) => i.requerimiento === g).map((i) => (
                  <tr key={i.id}>
                    <td>{i.numero}</td><td>{i.descripcion}</td><td>{i.casilla ?? ""}</td>
                    <td className="num">{i.monto_referencia === null ? "" : usd(i.monto_referencia)}</td>
                    <td><select className={`estado ${i.estado.toLowerCase()}`} value={i.estado}
                      onChange={(e) => cambiar(i.id, { estado: e.target.value })}>
                      {Object.entries(ESTADOS).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select></td>
                    <td><select value={i.entregado_en ?? ""} onChange={(e) => cambiar(i.id, { entregado_en: e.target.value ? Number(e.target.value) : null })}>
                      <option value="">—</option>
                      {escritos.map((s) => <option key={s.acto_id} value={s.acto_id}>Trámite {s.tramite ?? s.numero}</option>)}</select></td>
                    <td><input defaultValue={i.responsable ?? ""} onBlur={(e) => e.target.value !== (i.responsable ?? "") && cambiar(i.id, { responsable: e.target.value })} /></td>
                    <td><input defaultValue={i.observacion ?? ""} onBlur={(e) => e.target.value !== (i.observacion ?? "") && cambiar(i.id, { observacion: e.target.value })} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </section>
  );
}
