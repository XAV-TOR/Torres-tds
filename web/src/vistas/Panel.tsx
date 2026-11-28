import { useEffect, useState } from "react";
import { Alerta, Patrocinado, pedir } from "../api";
import Alertas from "./Alertas";

/** Tablero de la firma: todos los patrocinados y lo que vence o está pendiente, lo más urgente primero. */
export default function Panel({ abrirPatrocinado, abrirExpediente }: {
  abrirPatrocinado: (id: number) => void; abrirExpediente: (id: number) => void;
}) {
  const [alertas, setAlertas] = useState<Alerta[]>([]);
  const [lista, setLista] = useState<Patrocinado[]>([]);
  useEffect(() => {
    pedir<Alerta[]>("/api/alertas").then(setAlertas);
    pedir<Patrocinado[]>("/api/patrocinados").then(setLista);
  }, []);
  const cuenta = (n: string) => alertas.filter((a) => a.nivel === n).length;

  return (
    <>
      <h1>Panel de la firma</h1>
      <section className="kpis">
        <div className="kpi"><span>Patrocinados</span><b>{lista.length}</b>
          <small>{lista.reduce((s, p) => s + p.expedientes, 0)} expedientes</small></div>
        <div className="kpi rojo"><span>Urgentes</span><b>{cuenta("ROJO")}</b><small>vencen en 3 días hábiles o ya vencieron</small></div>
        <div className="kpi ambar"><span>Por atender</span><b>{cuenta("AMBAR")}</b><small>vencen pronto o sin confirmar</small></div>
        <div className="kpi"><span>Seguimiento</span><b>{cuenta("INFO")}</b><small>pendientes y caducidades</small></div>
      </section>
      <section>
        <h2>Patrocinados</h2>
        <div className="tarjetas">
          {lista.map((p) => (
            <button key={p.id} className="tarjeta caso" onClick={() => abrirPatrocinado(p.id)}>
              <b>{p.razon_social}</b><small>RUC {p.ruc}</small>
              <div>{p.expedientes} expedientes · {p.abiertos} abiertos</div>
              <div>{p.rojas > 0 && <span className="estado ratificada">{p.rojas} urgentes</span>}{" "}
                {p.ambar > 0 && <span className="estado por_confirmar">{p.ambar} por atender</span>}</div>
            </button>
          ))}
        </div>
      </section>
      <section>
        <h2>Alertas de todos los patrocinados</h2>
        <Alertas alertas={alertas} verPatrocinado
          abrir={(a) => a.expediente_id ? abrirExpediente(a.expediente_id) : abrirPatrocinado(a.cliente_id)} />
      </section>
    </>
  );
}
