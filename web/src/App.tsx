import { useEffect, useState } from "react";
import { Building2, CalendarDays, FileCheck2, FolderPlus, Inbox, LayoutDashboard, Scale } from "lucide-react";
import { CargarPdf, DatosLeidos, guardarEnActo, Lectura } from "./vistas/CargarPdf";
import { enviar, Expediente, Patrocinado as TipoPatrocinado, pedir } from "./api";
import Bitacora from "./vistas/Bitacora";
import ControlFolios from "./vistas/ControlFolios";
import Cronologia from "./vistas/Cronologia";
import Glosas from "./vistas/Glosas";
import Panel from "./vistas/Panel";
import Patrocinado from "./vistas/Patrocinado";
import Precedentes from "./vistas/Precedentes";
import PorConseguir from "./vistas/PorConseguir";
import Feriados from "./vistas/Feriados";
import Requerimientos from "./vistas/Requerimientos";
import ResumenExpediente from "./vistas/Resumen";
import Exposicion from "./vistas/Exposicion";
import ReportePatrocinado from "./vistas/Reporte";

const VISTAS = [
  ["resumen", "Resumen"], ["cronologia", "Cronología y plazos"], ["requerimientos", "Requerimientos"],
  ["glosas", "Glosas"], ["exposicion", "Exposición NIC 37"], ["documentos", "Documentos"], ["bitacora", "Bitácora"],
] as const;

type Pantalla = { tipo: "panel" } | { tipo: "patrocinado"; id: number } | { tipo: "reporte"; id: number } | { tipo: "expediente"; id: number }
  | { tipo: "precedentes" } | { tipo: "conseguir" } | { tipo: "feriados" } | { tipo: "folios" } | { tipo: "nuevo" };

export default function App() {
  const [expedientes, setExpedientes] = useState<Expediente[]>([]);
  const [patrocinados, setPatrocinados] = useState<TipoPatrocinado[]>([]);
  const [pantalla, setPantalla] = useState<Pantalla>({ tipo: "panel" });
  const [vista, setVista] = useState<string>("resumen");
  const [error, setError] = useState<string | null>(null);

  const cargar = () => Promise.all([
    pedir<Expediente[]>("/api/expedientes").then(setExpedientes),
    pedir<TipoPatrocinado[]>("/api/patrocinados").then(setPatrocinados),
  ]).catch((e) => setError(e.message));
  useEffect(() => { cargar(); }, []);

  const abrirExpediente = (id: number) => { setPantalla({ tipo: "expediente", id }); setVista("resumen"); };
  const expediente = pantalla.tipo === "expediente" ? expedientes.find((e) => e.id === pantalla.id) : undefined;
  const dueno = expediente && patrocinados.find((p) => p.ruc === expediente.ruc);
  const activo = (t: string, id?: number) =>
    pantalla.tipo === t && (id === undefined || ("id" in pantalla && pantalla.id === id)) ? "activo" : "";

  return (
    <div className="app">
      <aside className="menu">
        <button className="marca" onClick={() => setPantalla({ tipo: "panel" })}>
          <small>Defensa tributaria</small>
          <span className="logo">
            <img src="/brand/balanza.png" alt="Torres Business & Law Firm" />
            <span className="producto">Tax Defense Suite</span>
          </span>
        </button>
        <button className="nuevo" onClick={() => setPantalla({ tipo: "nuevo" })}><FolderPlus />Abrir expediente</button>

        <h3>Inicio</h3>
        <button className={activo("panel")} onClick={() => setPantalla({ tipo: "panel" })}><LayoutDashboard />Panel de la firma</button>

        <h3>Patrocinados</h3>
        {patrocinados.map((p) => (
          <button key={p.id} className={activo("patrocinado", p.id) || activo("reporte", p.id) || (dueno?.id === p.id ? "activo" : "")}
            onClick={() => setPantalla({ tipo: "patrocinado", id: p.id })}>
            <Building2 />
            <span className="texto">{p.razon_social}<small>{p.expedientes} expedientes</small></span>
            {p.rojas + p.ambar > 0 && <span className={`globo ${p.rojas ? "rojo" : ""}`} title="Alertas">{p.rojas + p.ambar}</span>}
          </button>
        ))}

        <h3>Jurisprudencia</h3>
        <button className={activo("precedentes")} onClick={() => setPantalla({ tipo: "precedentes" })}><Scale />Precedentes</button>
        <button className={activo("conseguir")} onClick={() => setPantalla({ tipo: "conseguir" })}><Inbox />Por conseguir</button>

        <h3>Herramientas</h3>
        <button className={activo("feriados")} onClick={() => setPantalla({ tipo: "feriados" })}><CalendarDays />Feriados</button>
        <button className={activo("folios")} onClick={() => setPantalla({ tipo: "folios" })}><FileCheck2 />Control de folios</button>
      </aside>

      <main>
        {error && <p className="aviso">{error}</p>}
        {pantalla.tipo === "panel" && <Panel abrirPatrocinado={(id) => setPantalla({ tipo: "patrocinado", id })}
          abrirExpediente={abrirExpediente} />}
        {pantalla.tipo === "patrocinado" && <Patrocinado id={pantalla.id} abrirExpediente={abrirExpediente}
          abrirReporte={() => setPantalla({ tipo: "reporte", id: pantalla.id })} />}
        {pantalla.tipo === "reporte" && <ReportePatrocinado id={pantalla.id}
          volver={() => setPantalla({ tipo: "patrocinado", id: pantalla.id })} />}
        {pantalla.tipo === "precedentes" && <Precedentes />}
        {pantalla.tipo === "conseguir" && <PorConseguir />}
        {pantalla.tipo === "feriados" && <Feriados />}
        {pantalla.tipo === "folios" && <ControlFolios />}
        {pantalla.tipo === "nuevo" && <NuevoExpediente cancelar={() => setPantalla({ tipo: "panel" })}
          listo={(id) => { cargar().then(() => { setPantalla({ tipo: "expediente", id }); setVista("cronologia"); }); }} />}
        {expediente && (
          <>
            {dueno && <button className="migas" onClick={() => setPantalla({ tipo: "patrocinado", id: dueno.id })}>
              ← {dueno.razon_social}</button>}
            <h1>{expediente.impuesto} {expediente.ejercicio}</h1>
            <p className="sub">Cantón de la autoridad o tribunal (sus feriados locales cuentan en los plazos):{" "}
              <select value={expediente.canton ?? ""} onChange={async (e) => {
                await enviar(`/api/expedientes/${expediente.id}/canton`, "POST", { canton: e.target.value || null });
                cargar();
              }}>
                <option value="">— solo feriados nacionales —</option>
                {["CUENCA", "GUAYAQUIL", "QUITO"].map((c) => <option key={c} value={c}>{c[0] + c.slice(1).toLowerCase()}</option>)}
              </select></p>
            <nav className="pestanas">
              {VISTAS.map(([k, n]) => <button key={k} className={vista === k ? "activa" : ""} onClick={() => setVista(k)}>{n}</button>)}
            </nav>
            {vista === "resumen" && <ResumenExpediente expediente={expediente.id} ir={setVista} />}
            {vista === "cronologia" && <Cronologia expediente={expediente.id} />}
            {vista === "requerimientos" && <Requerimientos expediente={expediente.id} />}
            {vista === "glosas" && <Glosas expediente={expediente.id} />}
            {vista === "exposicion" && <Exposicion expediente={expediente.id} />}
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
  const [leida, setLeida] = useState<{ lectura: Lectura; archivo: File } | null>(null);

  function alLeer(l: Lectura, archivo: File) {
    setLeida({ lectura: l, archivo });
    const v = (k: string) => (l.datos[k] ? String(l.datos[k].valor) : undefined);
    const nuevo = { ...f };
    for (const [campo, clave] of [["ruc", "ruc"], ["razon_social", "razon_social"], ["impuesto", "impuesto"],
      ["ejercicio", "ejercicio"], ["administracion", "administracion"], ["orden_numero", "numero"],
      ["orden_emision", "fecha_emision"], ["auditor_responsable", "auditor_responsable"], ["auditor_alterno", "auditor_alterno"],
      ["contador_ejercicio", "contador_ejercicio"], ["contador_actual", "contador_actual"]] as const) {
      if (v(clave)) nuevo[campo] = v(clave)!;
    }
    if (v("ciudad")) nuevo.canton = v("ciudad")!;
    setF(nuevo);
    if (l.tipo && l.tipo !== "ORDEN") setError("Este documento no parece una orden de determinación: revisa los datos.");
  }
  const campo = (k: string, nombre: string, tipo = "text") => (
    <label>{nombre}<input type={tipo} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );

  async function guardar() {
    setError(null);
    try {
      const r = await enviar<{ expediente_id: number; orden_acto_id: number | null }>("/api/expedientes", "POST", {
        ruc: f.ruc, razon_social: f.razon_social, impuesto: f.impuesto, ejercicio: Number(f.ejercicio),
        administracion: f.administracion || null, orden_numero: f.orden_numero, orden_emision: f.orden_emision || null,
        orden_notificacion: f.orden_notificacion || null, auditor_responsable: f.auditor_responsable || null,
        auditor_alterno: f.auditor_alterno || null, contador_ejercicio: f.contador_ejercicio || null,
        contador_actual: f.contador_actual || null,
      });
      if (f.canton) {
        const canton = f.canton.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase();
        await enviar(`/api/expedientes/${r.expediente_id}/canton`, "POST", { canton });
      }
      if (leida && r.orden_acto_id) await guardarEnActo(leida.archivo, r.orden_acto_id);
      listo(r.expediente_id);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section>
      <h1>Abrir expediente desde la orden de determinación</h1>
      <CargarPdf alLeer={alLeer} texto="Cargar la orden de determinación (PDF) y llenar solo" />
      {leida && <DatosLeidos lectura={leida.lectura} archivo={leida.archivo.name} />}
      <div className="tarjeta formulario">
        {campo("ruc", "RUC")}{campo("razon_social", "Razón social")}
        {campo("impuesto", "Impuesto")}{campo("ejercicio", "Ejercicio fiscal", "number")}
        {campo("orden_numero", "Número de la orden")}{campo("administracion", "Administración (p. ej. SRI Zonal 6)")}
        {campo("orden_emision", "Emisión de la orden", "date")}{campo("orden_notificacion", "Notificación de la orden", "date")}
        {campo("auditor_responsable", "Auditor responsable")}{campo("auditor_alterno", "Auditor alterno")}
        {campo("contador_ejercicio", "Contador del ejercicio")}{campo("contador_actual", "Contador actual")}
        {campo("canton", "Cantón de la autoridad (para los feriados locales)")}
        <div className="ancho">
          <button className="boton" onClick={guardar}>Abrir expediente</button>{" "}
          <button className="boton secundario" onClick={cancelar}>Cancelar</button>
          {error && <span className="aviso"> {error}</span>}
        </div>
      </div>
    </section>
  );
}
