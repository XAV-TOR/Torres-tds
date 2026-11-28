import { useEffect, useState } from "react";
import { enviar, fecha, pedir } from "../api";

type Feriado = { fecha: string; ambito: string; descripcion: string | null };
type Propuesta = { id: number; fecha: string; ambito: string; descripcion: string; origen: string; fuente: string | null;
  estado: string; revisado_por: string | null };
type Criterio = { valor: boolean; descripcion: string; validado_por: string | null; validado_en: string | null };
type Resultado = { cantones: string[]; anios: number[]; nuevas: unknown[]; avisos: string[] };

const ORIGEN: Record<string, string> = { REGLA: "Aniversario del cantón (Ley de Feriados)", NAGER: "Calendario público" };
const nombre = (a: string) => (a === "NACIONAL" ? "Nacional" : a[0] + a.slice(1).toLowerCase());

/** Calendario de feriados: nacionales y de cada cantón, con el botón «Actualizar hoy» que propone lo que falta. */
export default function Feriados() {
  const [anio, setAnio] = useState(new Date().getFullYear());
  const [datos, setDatos] = useState<{ feriados: Feriado[]; criterio_locales: Criterio | null } | null>(null);
  const [propuestas, setPropuestas] = useState<Propuesta[]>([]);
  const [resultado, setResultado] = useState<Resultado | null>(null);
  const [f, setF] = useState<Record<string, string>>({ ambito: "NACIONAL" });
  const [mensaje, setMensaje] = useState<string | null>(null);
  const [buscando, setBuscando] = useState(false);

  const cargar = () => {
    pedir<typeof datos>(`/api/feriados?anio=${anio}`).then(setDatos);
    pedir<Propuesta[]>("/api/feriados/propuestas").then(setPropuestas);
  };
  useEffect(cargar, [anio]);
  if (!datos) return <p>Cargando…</p>;

  async function actualizar() {
    setBuscando(true); setMensaje(null);
    try { setResultado(await enviar<Resultado>("/api/feriados/actualizar", "POST", {})); cargar(); }
    catch (e) { setMensaje((e as Error).message); } finally { setBuscando(false); }
  }
  async function resolver(p: Propuesta, aceptar: boolean) {
    const r = await enviar<{ plazos_recalculados: number }>(`/api/feriados/propuestas/${p.id}`, "POST", { aceptar });
    setMensaje(aceptar ? `Agregado. Plazos recalculados: ${r.plazos_recalculados}.` : "Propuesta rechazada.");
    cargar();
  }
  async function agregar() {
    try {
      const r = await enviar<{ plazos_recalculados: number }>("/api/feriados", "POST",
        { fecha: f.fecha, ambito: f.ambito, descripcion: `${f.descripcion}${f.fuente ? ` — fuente: ${f.fuente}` : ""}` });
      setMensaje(`Agregado. Plazos recalculados: ${r.plazos_recalculados}.`); setF({ ambito: f.ambito }); cargar();
    } catch (e) { setMensaje((e as Error).message); }
  }

  const pendientes = propuestas.filter((p) => p.estado === "PROPUESTO");
  const c = datos.criterio_locales;

  return (
    <>
      <h1>Feriados</h1>
      <p className="sub">Cada plazo descuenta los feriados nacionales y los del cantón de su autoridad o tribunal.
        {c && <> Feriados locales: <b>{c.valor ? "suspenden los plazos" : "no suspenden los plazos"}</b>
          {c.validado_por ? ` (validado por ${c.validado_por})` : " — criterio provisional, por validar"}.</>}</p>

      <p><button className="boton" onClick={actualizar} disabled={buscando}>
        {buscando ? "Buscando…" : "Actualizar hoy"}</button>{" "}
        <small>Busca los feriados que faltan este año y el próximo para los cantones de las causas abiertas.</small></p>
      {mensaje && <p className="aviso">{mensaje}</p>}
      {resultado && (
        <div className="tarjeta">
          <p>Cantones revisados: <b>{resultado.cantones.map(nombre).join(", ") || "ninguno"}</b> · años {resultado.anios.join(" y ")} ·{" "}
            <b>{resultado.nuevas.length}</b> propuestas nuevas.</p>
          {resultado.avisos.map((a) => <p key={a}><small className="aviso">{a}</small></p>)}
        </div>
      )}

      {pendientes.length > 0 && (
        <section>
          <h2>Por confirmar ({pendientes.length})</h2>
          <div className="tabla"><table>
            <thead><tr><th>Fecha</th><th>Ámbito</th><th>Feriado</th><th>De dónde sale</th><th></th></tr></thead>
            <tbody>{pendientes.map((p) => (
              <tr key={p.id}><td>{fecha(p.fecha)}</td><td>{nombre(p.ambito)}</td><td>{p.descripcion}</td>
                <td><small>{ORIGEN[p.origen]}{p.fuente?.startsWith("http") && <> · <a href={p.fuente} target="_blank" rel="noreferrer">ver</a></>}</small></td>
                <td><button className="boton" onClick={() => resolver(p, true)}>Agregar</button>{" "}
                  <button className="boton secundario" onClick={() => resolver(p, false)}>Rechazar</button></td></tr>))}
            </tbody></table></div>
        </section>
      )}

      <section>
        <h2>Calendario {" "}
          <select value={anio} onChange={(e) => setAnio(Number(e.target.value))}>
            {[2023, 2024, 2025, 2026, 2027].map((a) => <option key={a}>{a}</option>)}</select></h2>
        <div className="tabla"><table>
          <thead><tr><th>Fecha</th><th>Ámbito</th><th>Feriado</th></tr></thead>
          <tbody>{datos.feriados.length === 0 ? <tr><td colSpan={3}>Sin feriados cargados para {anio}.</td></tr> :
            datos.feriados.map((x) => (
              <tr key={x.fecha + x.ambito}><td>{fecha(x.fecha)}</td><td>{nombre(x.ambito)}</td><td>{x.descripcion}</td></tr>))}
          </tbody></table></div>
      </section>

      <section>
        <h2>Agregar a mano (decretos y casos especiales)</h2>
        <div className="formulario">
          <label>Fecha de descanso<input type="date" value={f.fecha ?? ""} onChange={(e) => setF({ ...f, fecha: e.target.value })} /></label>
          <label>Ámbito<input value={f.ambito} placeholder="NACIONAL o el cantón" onChange={(e) => setF({ ...f, ambito: e.target.value })} /></label>
          <label>Feriado<input value={f.descripcion ?? ""} placeholder="Decreto Ejecutivo 123: día adicional"
            onChange={(e) => setF({ ...f, descripcion: e.target.value })} /></label>
          <label className="ancho">Fuente (enlace o número de decreto)<input value={f.fuente ?? ""}
            onChange={(e) => setF({ ...f, fuente: e.target.value })} /></label>
        </div>
        <p><button className="boton" disabled={!f.fecha || !f.descripcion} onClick={agregar}>Agregar y recalcular plazos</button></p>
      </section>
    </>
  );
}
