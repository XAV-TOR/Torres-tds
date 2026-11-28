import { useEffect, useState } from "react";
import { CargarPdf, DatosLeidos, guardarEnActo, Lectura } from "./CargarPdf";
import { enviar, fecha, pedir } from "../api";

type Paso = {
  acto_id: number; etapa: string; tipo: string; numero: string | null; asunto: string | null; origen: string;
  tramite: string | null; firmado_por: string | null; fecha_emision: string | null; fecha_notificacion: string | null;
  responde_a: number | null; plazo_id: number | null; dias_habiles: number | null; vencimiento: string | null;
  cumplido_en: string | null; ampliacion_de: number | null; estado_plazo: string | null; dias_restantes?: number;
};

const ESTADO_PLAZO: Record<string, string> = {
  CUMPLIDO: "Cumplido", CUMPLIDO_TARDE: "Cumplido fuera de plazo", AMPLIADO: "Ampliado", VENCIDO: "Vencido",
  EN_CURSO: "En curso",
};

const TIPOS = [
  ["REQUERIMIENTO", "Requerimiento de información"], ["OFICIO", "Oficio"], ["ESCRITO", "Escrito o trámite del contribuyente"],
  ["ACTA_RECEPCION", "Acta de recepción"], ["DILIGENCIA", "Diligencia"], ["BORRADOR", "Acta borrador"],
  ["REPAROS", "Reparos al acta borrador"], ["ACTA_FINAL", "Acta de determinación"], ["RECLAMO", "Reclamo"],
  ["RESOLUCION", "Resolución"], ["RESOLUCION_PAGO", "Resolución de extinción o pago"], ["PAGO", "Pago"],
];

export default function Cronologia({ expediente }: { expediente: number }) {
  const [pasos, setPasos] = useState<Paso[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [abierto, setAbierto] = useState(false);

  const cargar = () => pedir<Paso[]>(`/api/expedientes/${expediente}/cronologia`).then(setPasos).catch((e) => setError(e.message));
  useEffect(() => { cargar(); }, [expediente]);

  const nombre = (id: number | null) => {
    const p = pasos.find((x) => x.acto_id === id);
    return p ? `${p.tipo} ${p.numero ?? p.tramite ?? ""}` : "";
  };

  return (
    <section>
      <div className="encabezado">
        <h2>Cronología del proceso</h2>
        <button className="boton" onClick={() => setAbierto(!abierto)}>{abierto ? "Cerrar" : "Registrar acto o escrito"}</button>
      </div>
      {error && <p className="aviso">{error}</p>}
      {abierto && <NuevoActo expediente={expediente} pasos={pasos} listo={() => { setAbierto(false); cargar(); }} />}
      <ol className="linea">
        {pasos.map((p) => (
          <li key={p.acto_id} className={p.origen === "CONTRIBUYENTE" ? "nuestro" : p.origen === "TRIBUNAL" ? "tribunal" : "sri"}>
            <div className="fecha">{fecha(p.fecha_notificacion ?? p.fecha_emision)}</div>
            <div className="cuerpo">
              <b>{p.tipo}</b> {p.numero && <span className="codigo">{p.numero}</span>}
              {p.tramite && <span className="codigo">Trámite {p.tramite}</span>}
              {p.asunto && <div>{p.asunto}</div>}
              <small>
                {p.origen === "CONTRIBUYENTE" ? "Presentado por el contribuyente" : p.origen === "TRIBUNAL" ? "Emitido por el tribunal" : "Emitido por el SRI"}
                {p.firmado_por && ` · firma ${p.firmado_por}`}
                {p.responde_a && ` · responde a ${nombre(p.responde_a)}`}
              </small>
              {p.plazo_id && (
                <div className={`plazo ${(p.estado_plazo ?? "").toLowerCase()}`}>
                  Plazo: {p.dias_habiles} días hábiles{p.ampliacion_de ? " (ampliación)" : ""} · vence {fecha(p.vencimiento)}
                  {" · "}{ESTADO_PLAZO[p.estado_plazo ?? ""] ?? p.estado_plazo}
                  {p.cumplido_en && ` el ${fecha(p.cumplido_en)}`}
                  {p.dias_restantes !== undefined && ` · quedan ${p.dias_restantes} días hábiles`}
                </div>
              )}
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function NuevoActo({ expediente, pasos, listo }: { expediente: number; pasos: Paso[]; listo: () => void }) {
  const [f, setF] = useState<Record<string, string>>({ etapa: "REQUERIMIENTO", origen: "SRI" });
  const [error, setError] = useState<string | null>(null);
  const [leida, setLeida] = useState<{ lectura: Lectura; archivo: File } | null>(null);

  function alLeer(l: Lectura, archivo: File) {
    setLeida({ lectura: l, archivo });
    const v = (k: string) => (l.datos[k] ? String(l.datos[k].valor) : undefined);
    const nuevo: Record<string, string> = { ...f, origen: "SRI" };
    if (l.tipo && TIPOS.some(([c]) => c === l.tipo)) nuevo.etapa = l.tipo;
    for (const [campo, clave] of [["numero", "numero"], ["asunto", "asunto"], ["tramite", "tramite"],
      ["fecha_emision", "fecha_emision"], ["plazo_dias", "plazo_dias"], ["firmado_por", "firmado_por"]] as const) {
      if (v(clave)) nuevo[campo] = v(clave)!;
    }
    // una ampliación se cuenta desde su notificación; se propone ampliar el último plazo en curso
    if (l.datos.es_ampliacion && conPlazo.length) nuevo.amplia = String(conPlazo[conPlazo.length - 1].plazo_id);
    setF(nuevo);
  }
  const cambia = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const conPlazo = pasos.filter((p) => p.plazo_id && !p.cumplido_en);

  async function guardar() {
    setError(null);
    const num = (k: string) => (f[k] ? Number(f[k]) : null);
    try {
      const r = await enviar<{ acto_id: number }>(`/api/expedientes/${expediente}/actos`, "POST", {
        etapa: f.etapa, numero: f.numero || null, asunto: f.asunto || null, origen: f.origen, tramite: f.tramite || null,
        firmado_por: f.firmado_por || null, responde_a: num("responde_a"), fecha_emision: f.fecha_emision || null,
        fecha_notificacion: f.fecha_notificacion || null, plazo_dias: num("plazo_dias"), amplia_plazo_de: num("amplia"),
        cumple_plazo: num("cumple"),
      });
      if (leida) await guardarEnActo(leida.archivo, r.acto_id);
      listo();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className="tarjeta formulario">
      <div className="ancho">
        <CargarPdf expediente={expediente} alLeer={alLeer} texto="Cargar el documento (PDF) y llenar solo" />
        {leida && <DatosLeidos lectura={leida.lectura} archivo={leida.archivo.name} />}
        {leida && <small className="tenue">Falta la fecha de notificación: ponla según el buzón del SRI o la casilla.</small>}
      </div>
      <label>Tipo<select value={f.etapa} onChange={cambia("etapa")}>{TIPOS.map(([c, n]) => <option key={c} value={c}>{n}</option>)}</select></label>
      <label>Origen<select value={f.origen} onChange={cambia("origen")}>
        <option value="SRI">SRI</option><option value="CONTRIBUYENTE">Contribuyente</option><option value="TRIBUNAL">Tribunal</option></select></label>
      <label>Número del acto<input value={f.numero ?? ""} onChange={cambia("numero")} placeholder="DZ6-..." /></label>
      <label>Trámite<input value={f.tramite ?? ""} onChange={cambia("tramite")} placeholder="1010120..." /></label>
      <label className="ancho">Asunto<input value={f.asunto ?? ""} onChange={cambia("asunto")} /></label>
      <label>Emisión<input type="date" value={f.fecha_emision ?? ""} onChange={cambia("fecha_emision")} /></label>
      <label>Notificación<input type="date" value={f.fecha_notificacion ?? ""} onChange={cambia("fecha_notificacion")} /></label>
      <label>Plazo (días hábiles)<input type="number" min={1} value={f.plazo_dias ?? ""} onChange={cambia("plazo_dias")} /></label>
      <label>Firmado por<input value={f.firmado_por ?? ""} onChange={cambia("firmado_por")} /></label>
      <label>Responde a<select value={f.responde_a ?? ""} onChange={cambia("responde_a")}>
        <option value="">—</option>{pasos.map((p) => <option key={p.acto_id} value={p.acto_id}>{p.tipo} {p.numero ?? p.tramite}</option>)}</select></label>
      <label>Amplía el plazo de<select value={f.amplia ?? ""} onChange={cambia("amplia")}>
        <option value="">—</option>{conPlazo.map((p) => <option key={p.plazo_id} value={p.plazo_id!}>{p.tipo} {p.numero} (vence {fecha(p.vencimiento)})</option>)}</select></label>
      <label>Cumple el plazo de<select value={f.cumple ?? ""} onChange={cambia("cumple")}>
        <option value="">—</option>{conPlazo.map((p) => <option key={p.plazo_id} value={p.plazo_id!}>{p.tipo} {p.numero} (vence {fecha(p.vencimiento)})</option>)}</select></label>
      <div className="ancho"><button className="boton" onClick={guardar}>Guardar</button>{error && <span className="aviso"> {error}</span>}</div>
    </div>
  );
}
