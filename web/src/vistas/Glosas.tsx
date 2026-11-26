import { useEffect, useState } from "react";
import { pedir, usd } from "../api";

type Glosa = {
  id: number; casilla: string; seccion: string; concepto: string; causal: string; afecta: string;
  valor_borrador: number | null; valor_final: number | null; estado: string; postura: string | null;
};

const ESTADO: Record<string, string> = {
  RATIFICADA: "Ratificada", REDUCIDA: "Reducida", DESVANECIDA: "Desvanecida", POR_CONFIRMAR: "Por confirmar",
  RECLASIFICACION: "Reclasificación", SIN_BORRADOR: "Sin borrador cargado",
};

export default function Glosas({ expediente }: { expediente: number }) {
  const [glosas, setGlosas] = useState<Glosa[]>([]);
  useEffect(() => { pedir<Glosa[]>(`/api/expedientes/${expediente}/glosas`).then(setGlosas); }, [expediente]);
  return (
    <section>
      <h2>Glosas</h2>
      {!glosas.length && <p>Las glosas aparecen cuando se registra el acta borrador.</p>}
      {glosas.length > 0 && (
        <div className="tabla">
          <table>
            <thead><tr><th>Casilla</th><th>Sección</th><th>Concepto</th><th>Causal</th><th className="num">Borrador</th>
              <th className="num">Acta final</th><th className="num">Desvanecido</th><th>Estado</th></tr></thead>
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
      )}
    </section>
  );
}
