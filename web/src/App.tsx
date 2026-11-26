import { useEffect, useState } from "react";
import { enviar, Expediente, pedir } from "./api";
import Bitacora from "./vistas/Bitacora";
import ControlFolios from "./vistas/ControlFolios";
import Cronologia from "./vistas/Cronologia";
import Glosas from "./vistas/Glosas";
import Requerimientos from "./vistas/Requerimientos";
import ResumenExpediente from "./vistas/Resumen";

const VISTAS = [
  ["resumen", "Resumen"], ["cronologia", "Cronología y plazos"], ["requerimientos", "Requerimientos"],
  ["glosas", "Glosas"], ["documentos", "Documentos"], ["bitacora", "Bitácora"],
] as const;

export default function App() {
  const [expedientes, setExpedientes] = useState<Expediente[]>([]);
  const [actual, setActual] = useState<number | null>(null);
  const [vista, setVista] = useState<string>("resumen");
  const [nuevo, setNuevo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const cargar = (elegir?: number) => pedir<Expediente[]>("/api/expedientes")
    .then((lista) => { setExpedientes(lista); setActual(elegir ?? actual ?? lista[0]?.id ?? null); })
    .catch((e) => setError(e.message));
  useEffect(() => { cargar(); }, []);

  const expediente = expedientes.find((e) => e.id === actual);

  return (
    <div className="app">
      <aside className="menu">
        <div className="marca">
          <img src="/balanza-blanca.png" alt="" />
          <div><strong>Torres TDS</strong><span>Tax Defense Suite</span></div>
        </div>
        <button className="nuevo" onClick={() => setNuevo(true)}>+ Abrir expediente</button>
        <h3>Expedientes</h3>
        {expedientes.map((e) => (
          <button key={e.id} className={e.id === actual && !nuevo ? "activo" : ""}
            onClick={() => { setActual(e.id); setNuevo(false); setVista("resumen"); }}>
            {e.razon_social}<small>{e.impuesto} {e.ejercicio} · {e.estado}</small>
          </button>
        ))}
      </aside>

      <main>
        {error && <p className="aviso">{error}</p>}
        {nuevo && <NuevoExpediente cancelar={() => setNuevo(false)} listo={(id) => { setNuevo(false); setVista("cronologia"); cargar(id); }} />}
        {!nuevo && expediente && (
          <>
            <h1>{expediente.razon_social} — {expediente.impuesto} {expediente.ejercicio}</h1>
            <nav className="pestanas">
              {VISTAS.map(([k, n]) => <button key={k} className={vista === k ? "activa" : ""} onClick={() => setVista(k)}>{n}</button>)}
            </nav>
            {vista === "resumen" && <ResumenExpediente expediente={expediente.id} ir={setVista} />}
            {vista === "cronologia" && <Cronologia expediente={expediente.id} />}
            {vista === "requerimientos" && <Requerimientos expediente={expediente.id} />}
            {vista === "glosas" && <Glosas expediente={expediente.id} />}
            {vista === "documentos" && <ControlFolios />}
            {vista === "bitacora" && <Bitacora expediente={expediente.id} />}
          </>
        )}
      </main>
    </div>
  );
}

function NuevoExpediente({ cancelar, listo }: { cancelar: () => void; listo: (id: number) => void }) {
  const [f, setF] = useState<Record<string, string>>({ impuesto: "Impuesto a la Renta", ejercicio: String(new Date().getFullYear() - 1) });
  const [error, setError] = useState<string | null>(null);
  const campo = (k: string, nombre: string, tipo = "text") => (
    <label>{nombre}<input type={tipo} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );

  async function guardar() {
    setError(null);
    try {
      const r = await enviar<{ expediente_id: number }>("/api/expedientes", "POST", {
        ruc: f.ruc, razon_social: f.razon_social, impuesto: f.impuesto, ejercicio: Number(f.ejercicio),
        administracion: f.administracion || null, orden_numero: f.orden_numero, orden_emision: f.orden_emision || null,
        orden_notificacion: f.orden_notificacion || null, auditor_responsable: f.auditor_responsable || null,
        auditor_alterno: f.auditor_alterno || null, contador_ejercicio: f.contador_ejercicio || null,
        contador_actual: f.contador_actual || null,
      });
      listo(r.expediente_id);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section>
      <h1>Abrir expediente desde la orden de determinación</h1>
      <div className="tarjeta formulario">
        {campo("ruc", "RUC")}{campo("razon_social", "Razón social")}
        {campo("impuesto", "Impuesto")}{campo("ejercicio", "Ejercicio fiscal", "number")}
        {campo("orden_numero", "Número de la orden")}{campo("administracion", "Administración (p. ej. SRI Zonal 6)")}
        {campo("orden_emision", "Emisión de la orden", "date")}{campo("orden_notificacion", "Notificación de la orden", "date")}
        {campo("auditor_responsable", "Auditor responsable")}{campo("auditor_alterno", "Auditor alterno")}
        {campo("contador_ejercicio", "Contador del ejercicio")}{campo("contador_actual", "Contador actual")}
        <div className="ancho">
          <button className="boton" onClick={guardar}>Abrir expediente</button>{" "}
          <button className="boton secundario" onClick={cancelar}>Cancelar</button>
          {error && <span className="aviso"> {error}</span>}
        </div>
      </div>
    </section>
  );
}
