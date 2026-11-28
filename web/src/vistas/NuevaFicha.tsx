import { useState } from "react";
import { enviar } from "../api";

type Leida = { proceso: string; administracion: string | null; decision: string | null; ponente: string | null;
  extracto: string };

const RESULTADOS = [["FAVORABLE", "Favorable al contribuyente"], ["DESFAVORABLE", "Desfavorable"], ["PARCIAL", "Parcial"]];

/** Carga caso por caso: se sube la sentencia (PDF de la fuente oficial), el sistema propone los datos y el abogado
 *  escribe la regla, el resultado y las causales. Nada se guarda sin esa revisión. */
export default function NuevaFicha({ listo, cancelar }: { listo: () => void; cancelar: () => void }) {
  const [leidas, setLeidas] = useState<Leida[]>([]);
  const [f, setF] = useState<Record<string, string>>({ instancia: "CORTE_NACIONAL", resultado: "FAVORABLE",
    organo: "Sala Especializada de lo Contencioso Tributario (Corte Nacional)", ciudad: "Quito" });
  const [error, setError] = useState<string | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const campo = (k: string, nombre: string, tipo = "text") => (
    <label>{nombre}<input type={tipo} value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );

  async function leer(archivo: File) {
    setError(null); setLeyendo(true);
    const datos = new FormData(); datos.append("archivo", archivo);
    try {
      const r = await fetch("/api/precedentes/leer", { method: "POST", body: datos });
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail ?? "no se pudo leer el PDF");
      setLeidas(j.sentencias);
      if (j.sentencias.length === 1) elegir(j.sentencias[0], archivo.name);
      else setF({ ...f, fuente: `PDF cargado: ${archivo.name}` });
    } catch (e) { setError((e as Error).message); } finally { setLeyendo(false); }
  }

  function elegir(s: Leida, nombre?: string) {
    setF({ ...f, proceso: s.proceso, administracion: s.administracion ?? "", resumen: s.decision ? `Decisión: ${s.decision}` : "",
      fuente: f.fuente ?? `PDF cargado: ${nombre ?? ""}`, texto_oficial: s.extracto.slice(0, 1200) });
  }

  async function guardar() {
    setError(null);
    try {
      const causales = (f.causales ?? "").split(",").map((c) => c.trim()).filter(Boolean)
        .map((c) => ({ causal: c, resultado: f.resultado }));
      await enviar("/api/precedentes/importar", "POST", { precedentes: [{
        proceso: f.proceso, instancia: f.instancia, organo: f.organo, ciudad: f.ciudad || null, fecha: f.fecha,
        administracion: f.administracion, materia: f.materia || null, resultado: f.resultado, regla: f.regla,
        resumen: f.resumen || null, fuente: f.fuente, texto_oficial: f.texto_oficial || null, causales }] });
      listo();
    } catch (e) { setError((e as Error).message); }
  }

  return (
    <section className="tarjeta">
      <h2>Nueva ficha de precedente</h2>
      <p className="sub">Sube la sentencia descargada de la fuente oficial (SATJE o Registro Oficial). Si el PDF trae varias, elige una.</p>
      <input type="file" accept="application/pdf" disabled={leyendo} onChange={(e) => e.target.files?.[0] && leer(e.target.files[0])} />
      {leyendo && <p>Leyendo…</p>}
      {leidas.length > 1 && (
        <ul>{leidas.map((s, i) => (
          <li key={i}><button className="boton secundario" onClick={() => elegir(s)}>{s.proceso || "sin número"}</button>
            {" "}{s.administracion ?? ""} {s.decision ? `· ${s.decision}` : ""}</li>))}</ul>
      )}
      <div className="formulario">
        {campo("proceso", "Número de proceso")}{campo("fecha", "Fecha de la sentencia", "date")}
        <label>Instancia<select value={f.instancia} onChange={(e) => setF({ ...f, instancia: e.target.value })}>
          <option value="CORTE_NACIONAL">Corte Nacional</option><option value="TRIBUNAL_DISTRITAL">Tribunal distrital</option>
          <option value="CORTE_CONSTITUCIONAL">Corte Constitucional</option></select></label>
        {campo("organo", "Órgano")}{campo("ciudad", "Ciudad")}{campo("administracion", "Administración (SRI, SENAE, GAD)")}
        {campo("materia", "Materia")}
        <label>Resultado para el contribuyente<select value={f.resultado} onChange={(e) => setF({ ...f, resultado: e.target.value })}>
          {RESULTADOS.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
        <label className="ancho">Regla (la razón de la decisión, en una o dos oraciones)
          <textarea value={f.regla ?? ""} onChange={(e) => setF({ ...f, regla: e.target.value })} /></label>
        <label className="ancho">Causales (separadas por comas, con los mismos nombres de las glosas)
          <input value={f.causales ?? ""} onChange={(e) => setF({ ...f, causales: e.target.value })} /></label>
        {campo("fuente", "Fuente (dónde está el texto oficial)")}
        <div className="ancho">
          <button className="boton" disabled={!f.proceso || !f.fecha || !f.regla || !f.administracion || !f.fuente} onClick={guardar}>
            Guardar ficha</button>{" "}
          <button className="boton secundario" onClick={cancelar}>Cancelar</button>
          {error && <span className="aviso"> {error}</span>}
        </div>
      </div>
    </section>
  );
}
