import { useEffect, useState } from "react";

type Expediente = { id: number; ruc: string; razon_social: string; impuesto: string; ejercicio: number; estado: string };
type Glosa = {
  id: number; casilla: string; seccion: string; concepto: string; causal: string; afecta: string;
  valor_borrador: number | null; valor_final: number | null; estado: string; postura: string | null;
};
type Resumen = {
  conciliacion_borrador: number; conciliacion_final_estimado: number; conciliacion_por_confirmar: number;
  desvanecido: number; porcentaje_desvanecido: number | null; exito_sobre_impugnado: number | null;
  glosas_por_confirmar: number;
};
type Folios = {
  sha256: string; resumen: string; paginas_pdf: number; paginas_unicas: number; total_declarado: number | null;
  faltantes: { desde: number; hasta: number }[]; duplicadas: { pagina_pdf: number; repite: number }[];
  por_verificar: { pagina_pdf: number; desde: number; hasta: number }[];
};

const usd = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : v.toLocaleString("es-EC", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : `${v.toLocaleString("es-EC", { maximumFractionDigits: 1 })} %`;

const ESTADO: Record<string, string> = {
  RATIFICADA: "Ratificada", REDUCIDA: "Reducida", DESVANECIDA: "Desvanecida",
  POR_CONFIRMAR: "Por confirmar", RECLASIFICACION: "Reclasificación",
};

async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  const r = await fetch(ruta, init);
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? `Error ${r.status}`);
  return r.json();
}

export default function App() {
  const [expedientes, setExpedientes] = useState<Expediente[]>([]);
  const [actual, setActual] = useState<number | null>(null);
  const [glosas, setGlosas] = useState<Glosa[]>([]);
  const [resumen, setResumen] = useState<Resumen | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    pedir<Expediente[]>("/api/expedientes")
      .then((lista) => { setExpedientes(lista); if (lista.length) setActual(lista[0].id); })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (actual === null) return;
    Promise.all([
      pedir<Glosa[]>(`/api/expedientes/${actual}/glosas`),
      pedir<Resumen>(`/api/expedientes/${actual}/resumen`),
    ]).then(([g, r]) => { setGlosas(g); setResumen(r); }).catch((e) => setError(e.message));
  }, [actual]);

  const expediente = expedientes.find((e) => e.id === actual);

  return (
    <div className="app">
      <aside className="menu">
        <div className="marca">
          <img src="/balanza-blanca.png" alt="" />
          <div><strong>Torres TDS</strong><span>Tax Defense Suite</span></div>
        </div>
        <h3>Expedientes</h3>
        {expedientes.map((e) => (
          <button key={e.id} className={e.id === actual ? "activo" : ""} onClick={() => setActual(e.id)}>
            {e.razon_social}<small>{e.impuesto} {e.ejercicio} · {e.estado}</small>
          </button>
        ))}
      </aside>

      <main>
        {error && <p className="aviso">{error}</p>}
        {expediente && <h1>{expediente.razon_social} — {expediente.impuesto} {expediente.ejercicio}</h1>}

        {resumen && (
          <section className="kpis">
            <div className="kpi"><span>Glosas en el acta borrador</span><b>{usd(resumen.conciliacion_borrador)}</b></div>
            <div className="kpi"><span>Acta final (estimada)</span><b>{usd(resumen.conciliacion_final_estimado)}</b>
              {resumen.glosas_por_confirmar > 0 &&
                <small>{resumen.glosas_por_confirmar} glosas por confirmar ({usd(resumen.conciliacion_por_confirmar)})</small>}</div>
            <div className="kpi verde"><span>Desvanecido</span><b>{usd(resumen.desvanecido)}</b>
              <small>{pct(resumen.porcentaje_desvanecido)} del borrador</small></div>
            <div className="kpi"><span>Éxito sobre lo impugnado</span><b>{pct(resumen.exito_sobre_impugnado)}</b></div>
          </section>
        )}

        <ControlFolios />

        <section>
          <h2>Glosas</h2>
          <div className="tabla">
            <table>
              <thead>
                <tr><th>Casilla</th><th>Sección</th><th>Concepto</th><th>Causal</th>
                  <th className="num">Borrador</th><th className="num">Acta final</th><th className="num">Desvanecido</th>
                  <th>Estado</th></tr>
              </thead>
              <tbody>
                {glosas.map((g) => (
                  <tr key={g.id}>
                    <td>{g.casilla}</td><td>{g.seccion}</td><td>{g.concepto}</td><td>{g.causal}</td>
                    <td className="num">{usd(g.valor_borrador)}</td><td className="num">{usd(g.valor_final)}</td>
                    <td className="num">{g.valor_final === null ? "—" : usd((g.valor_borrador ?? 0) - g.valor_final)}</td>
                    <td><span className={`estado ${g.estado.toLowerCase()}`}>{ESTADO[g.estado] ?? g.estado}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>
  );
}

function ControlFolios() {
  const [resultado, setResultado] = useState<Folios | null>(null);
  const [leyendo, setLeyendo] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function revisar(archivo: File) {
    setLeyendo(true); setError(null); setResultado(null);
    const datos = new FormData();
    datos.append("archivo", archivo);
    try {
      setResultado(await pedir<Folios>("/api/documentos/folios", { method: "POST", body: datos }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLeyendo(false);
    }
  }

  return (
    <section className="tarjeta">
      <h2>Control de folios</h2>
      <p>Sube el PDF escaneado de un acta: el sistema lee «Página X de N» en cada hoja y te dice qué falta y qué se repite.</p>
      <input type="file" accept="application/pdf" disabled={leyendo}
        onChange={(e) => e.target.files?.[0] && revisar(e.target.files[0])} />
      {leyendo && <p>Leyendo páginas… (un acta de 300 páginas toma varios minutos)</p>}
      {error && <p className="aviso">{error}</p>}
      {resultado && (
        <div className="folios">
          <p><b>{resultado.resumen}</b></p>
          {resultado.faltantes.length > 0 &&
            <p>Faltan: {resultado.faltantes.map((f) => f.desde === f.hasta ? f.desde : `${f.desde}–${f.hasta}`).join(", ")}</p>}
          {resultado.duplicadas.length > 0 &&
            <p>Duplicadas (página del PDF → repite a): {resultado.duplicadas.map((d) => `${d.pagina_pdf}→${d.repite}`).join(", ")}</p>}
          {resultado.por_verificar.length > 0 &&
            <p className="aviso">Verificar a mano: {resultado.por_verificar
              .map((d) => `PDF ${d.pagina_pdf} (entre ${d.desde} y ${d.hasta})`).join(", ")}</p>}
          <small>Huella SHA-256: {resultado.sha256}</small>
        </div>
      )}
    </section>
  );
}
