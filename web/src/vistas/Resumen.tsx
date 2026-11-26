import { useEffect, useState } from "react";
import { pct, pedir, usd } from "../api";

type Resumen = {
  glosas: number; conciliacion_borrador: number; conciliacion_final_estimado: number; conciliacion_por_confirmar: number;
  desvanecido: number; porcentaje_desvanecido: number | null; exito_sobre_impugnado: number | null; glosas_por_confirmar: number;
  glosas_sin_borrador: number; conciliacion_sin_borrador: number;
};
type Paso = { etapa: string; tipo: string; numero: string | null; vencimiento: string | null; estado_plazo: string | null; dias_restantes?: number };
type Item = { estado: string };

export default function ResumenExpediente({ expediente, ir }: { expediente: number; ir: (vista: string) => void }) {
  const [r, setR] = useState<Resumen | null>(null);
  const [pasos, setPasos] = useState<Paso[]>([]);
  const [items, setItems] = useState<Item[]>([]);

  useEffect(() => {
    pedir<Resumen>(`/api/expedientes/${expediente}/resumen`).then(setR);
    pedir<Paso[]>(`/api/expedientes/${expediente}/cronologia`).then(setPasos);
    pedir<Item[]>(`/api/expedientes/${expediente}/requerimientos`).then(setItems);
  }, [expediente]);

  const ultimo = pasos[pasos.length - 1];
  const enCurso = pasos.filter((p) => p.estado_plazo === "EN_CURSO");
  const vencidos = pasos.filter((p) => p.estado_plazo === "VENCIDO");
  const pendientes = items.filter((i) => i.estado !== "ENTREGADO").length;

  return (
    <>
      <section className="kpis">
        <div className="kpi" onClick={() => ir("cronologia")}><span>Etapa actual</span>
          <b className="texto">{ultimo ? ultimo.tipo : "—"}</b><small>{pasos.length} actos registrados</small></div>
        <div className={`kpi ${vencidos.length ? "rojo" : enCurso.length ? "naranja" : ""}`} onClick={() => ir("cronologia")}>
          <span>Plazos</span><b>{enCurso.length} en curso</b>
          <small>{vencidos.length ? `${vencidos.length} vencido(s)` :
            enCurso.length && enCurso[0].dias_restantes !== undefined ? `el próximo vence en ${enCurso[0].dias_restantes} días hábiles` : "sin plazos abiertos"}</small></div>
        <div className={`kpi ${pendientes ? "naranja" : ""}`} onClick={() => ir("requerimientos")}><span>Ítems de requerimientos</span>
          <b>{items.length ? `${items.length - pendientes} de ${items.length}` : "—"}</b><small>{items.length ? "entregados" : "sin requerimientos"}</small></div>
        <div className="kpi" onClick={() => ir("glosas")}><span>Glosas</span><b>{r?.glosas ?? 0}</b>
          <small>{r && r.glosas ? `${usd(r.conciliacion_borrador)} en el borrador` : "aún no hay acta borrador"}</small></div>
      </section>

      {r && r.glosas > 0 && (
        <section className="kpis">
          <div className="kpi"><span>Glosas en el acta borrador</span><b>{usd(r.conciliacion_borrador)}</b></div>
          <div className="kpi"><span>Acta final (estimada)</span><b>{usd(r.conciliacion_final_estimado)}</b>
            {r.glosas_por_confirmar > 0 && <small>{r.glosas_por_confirmar} glosas por confirmar ({usd(r.conciliacion_por_confirmar)})</small>}</div>
          <div className="kpi verde"><span>Desvanecido</span><b>{usd(r.desvanecido)}</b><small>{pct(r.porcentaje_desvanecido)} del borrador</small>
            {r.glosas_sin_borrador > 0 && <small className="aviso">{r.glosas_sin_borrador} glosas ({usd(r.conciliacion_sin_borrador)}) sin acta borrador cargada: el desvanecido solo mide las que tienen las dos etapas</small>}</div>
          <div className="kpi"><span>Éxito sobre lo impugnado</span><b>{pct(r.exito_sobre_impugnado)}</b></div>
        </section>
      )}
    </>
  );
}
