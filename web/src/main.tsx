import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./estilos.css";

// Fila marcada (como la hoja de Servicios Tributarios): un clic marca la fila en azul Torres; otro clic la desmarca.
document.addEventListener("click", (e) => {
  const objetivo = e.target as HTMLElement;
  if (objetivo.closest("button, a, input, select, textarea")) return;
  const fila = objetivo.closest(".tabla tbody tr");
  if (!fila) return;
  const ya = fila.classList.contains("marcada");
  fila.closest("tbody")?.querySelectorAll("tr.marcada").forEach((f) => f.classList.remove("marcada"));
  if (!ya) fila.classList.add("marcada");
});

createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
