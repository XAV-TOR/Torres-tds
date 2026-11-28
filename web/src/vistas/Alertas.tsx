import { Alerta, fecha, TIPO_ALERTA } from "../api";

/** Lista de alertas por nivel: rojo (vence o venció), ámbar (pronto o sin confirmar), informativo. */
export default function Alertas({ alertas, verPatrocinado, abrir }: {
  alertas: Alerta[]; verPatrocinado?: boolean; abrir?: (a: Alerta) => void;
}) {
  if (alertas.length === 0) return <p className="tarjeta">Sin alertas: no hay plazos abiertos ni pendientes.</p>;
  return (
    <ul className="alertas">
      {alertas.map((a, i) => (
        <li key={i} className={`alerta ${a.nivel.toLowerCase()}`} onClick={() => abrir?.(a)}>
          <span className="nivel">{TIPO_ALERTA[a.tipo] ?? a.tipo}</span>
          <div>
            <b>{verPatrocinado ? `${a.razon_social} · ` : ""}{a.caso}</b>
            <div>{a.mensaje}</div>
          </div>
          {a.fecha && <span className="cuando">{fecha(a.fecha)}</span>}
        </li>
      ))}
    </ul>
  );
}
