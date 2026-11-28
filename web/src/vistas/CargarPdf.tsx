import { useState } from "react";
import { FileUp } from "lucide-react";

export type Lectura = {
  tipo: string | null; paginas: number; con_ocr: boolean; avisos: string[]; huella: string;
  datos: Record<string, { valor: string | number | boolean; fuente: string }>;
};

const NOMBRE: Record<string, string> = {
  numero: "Número", asunto: "Asunto", razon_social: "Sujeto pasivo", ruc: "RUC", administracion: "Administración",
  tramite: "Trámite", impuesto: "Impuesto", ejercicio: "Ejercicio", fecha_emision: "Emisión", ciudad: "Ciudad",
  auditor_responsable: "Auditor responsable", auditor_alterno: "Auditor alterno", contador_actual: "Contador actual",
  contador_ejercicio: "Contador del ejercicio", representante: "Representante legal", firmado_por: "Firmado por",
  plazo_dias: "Plazo (días hábiles)", es_ampliacion: "Concede ampliación",
};

/** Sube un PDF del SRI, lo lee en la máquina de la firma y devuelve los datos propuestos para llenar el formulario. */
export function CargarPdf({ expediente, alLeer, texto }: {
  expediente?: number; alLeer: (l: Lectura, archivo: File) => void; texto: string;
}) {
  const [leyendo, setLeyendo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  async function leer(archivo: File) {
    setLeyendo(true); setError(null);
    const datos = new FormData();
    datos.append("archivo", archivo);
    if (expediente) datos.append("expediente_id", String(expediente));
    try {
      const r = await fetch("/api/documentos/leer", { method: "POST", body: datos });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail ?? "no se pudo leer el PDF");
      alLeer(j, archivo);
    } catch (e) { setError((e as Error).message); } finally { setLeyendo(false); }
  }
  return (
    <div className="cargar-pdf">
      <label className="boton">
        <FileUp size={16} /> {leyendo ? "Leyendo el documento…" : texto}
        <input type="file" accept="application/pdf" hidden disabled={leyendo}
          onChange={(e) => { const f = e.target.files?.[0]; if (f) leer(f); e.target.value = ""; }} />
      </label>
      <small className="tenue"> Se lee en la máquina de la firma; nada sale del sistema. Revisa los datos antes de guardar.</small>
      {error && <p className="aviso">{error}</p>}
    </div>
  );
}

/** Lo que se leyó, con el pedazo de texto de donde salió cada dato, para verificarlo contra el documento (regla 4). */
export function DatosLeidos({ lectura, archivo }: { lectura: Lectura; archivo: string }) {
  return (
    <div className="tarjeta leidos">
      <b>Leído de {archivo}</b> <small className="tenue">· {lectura.paginas} páginas{lectura.con_ocr ? " · con OCR" : ""}
        · huella {lectura.huella.slice(0, 12)}…</small>
      {lectura.avisos.map((a) => <p key={a} className="aviso"><small>{a}</small></p>)}
      <table><tbody>{Object.entries(lectura.datos).map(([k, d]) => (
        <tr key={k}><td><small>{NOMBRE[k] ?? k}</small></td><td><b>{String(d.valor === true ? "sí" : d.valor)}</b></td>
          <td><small className="tenue">«{d.fuente}»</small></td></tr>))}
      </tbody></table>
    </div>
  );
}

/** Guarda el PDF en el acto (almacenamiento local de expedientes, con huella y control de folios). */
export async function guardarEnActo(archivo: File, acto: number) {
  const datos = new FormData();
  datos.append("archivo", archivo);
  datos.append("acto_id", String(acto));
  const r = await fetch("/api/documentos/folios", { method: "POST", body: datos });
  if (!r.ok) throw new Error((await r.json()).detail ?? "no se pudo guardar el documento");
}
