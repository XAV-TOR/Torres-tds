import { useEffect, useState } from "react";
import { pedir } from "../api";

type Cambio = { cuando: string; usuario: string; tabla: string; registro_id: number; campo: string | null; anterior: string | null; nuevo: string | null };

const TABLA: Record<string, string> = { expediente: "Expediente", acto: "Acto", plazo: "Plazo", requerimiento_item: "Ítem de requerimiento" };

export default function Bitacora({ expediente }: { expediente: number }) {
  const [cambios, setCambios] = useState<Cambio[]>([]);
  useEffect(() => { pedir<Cambio[]>(`/api/expedientes/${expediente}/bitacora`).then(setCambios); }, [expediente]);
  return (
    <section>
      <h2>Bitácora</h2>
      <p>Quién cambió qué y cuándo. Nada se borra: cada cambio queda con su valor anterior.</p>
      <div className="tabla">
        <table>
          <thead><tr><th>Cuándo</th><th>Usuario</th><th>Qué</th><th>Campo</th><th>Antes</th><th>Después</th></tr></thead>
          <tbody>
            {cambios.map((c, n) => (
              <tr key={n}>
                <td>{new Date(c.cuando).toLocaleString("es-EC")}</td><td>{c.usuario}</td>
                <td>{TABLA[c.tabla] ?? c.tabla} #{c.registro_id}</td><td>{c.campo ?? "creación"}</td>
                <td>{c.anterior ?? ""}</td><td>{c.nuevo ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
