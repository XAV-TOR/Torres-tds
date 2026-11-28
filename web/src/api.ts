export async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await fetch(ruta, init);
  if (!r.ok) {
    const cuerpo = await r.json().catch(() => ({}));
    const detalle = Array.isArray(cuerpo.detail) ? cuerpo.detail.map((d: { msg: string }) => d.msg).join("; ") : cuerpo.detail;
    throw new Error(detalle ?? `Error ${r.status}`);
  }
  return r.json();
}

export const enviar = <T>(ruta: string, metodo: string, datos: unknown) =>
  pedir<T>(ruta, { method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos) });

export const usd = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : v.toLocaleString("es-EC", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : `${v.toLocaleString("es-EC", { maximumFractionDigits: 1 })} %`;

export const fecha = (v: string | null | undefined) =>
  v ? new Date(`${v.slice(0, 10)}T12:00:00`).toLocaleDateString("es-EC", { day: "2-digit", month: "short", year: "numeric" }) : "—";

export type Expediente = {
  id: number; ruc: string; razon_social: string; impuesto: string; ejercicio: number; via_procesal: string; estado: string; canton: string | null;
};

export type Alerta = {
  cliente_id: number; razon_social: string; expediente_id: number | null; caso: string; tipo: string;
  nivel: "ROJO" | "AMBAR" | "INFO"; mensaje: string; fecha: string | null; dias_habiles: number | null;
};

export type Patrocinado = {
  id: number; ruc: string; razon_social: string; expedientes: number; abiertos: number; rojas: number; ambar: number;
};

export const TIPO_ALERTA: Record<string, string> = {
  PLAZO: "Plazo", ITEMS: "Requerimiento", PENDIENTE: "Pendiente", CADUCIDAD: "Caducidad", DECLARACION: "Declaración",
};
