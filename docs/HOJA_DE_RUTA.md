# Hoja de ruta — Torres TDS

Documento completo y editable: «Torres TDS — Hoja de ruta del sistema de defensa tributaria» (Claude Docs).
Este archivo resume las fases y sus criterios de cierre.

| Fase | Duración estimada | Entregables | Criterio de cierre |
| --- | --- | --- | --- |
| 0. Cimientos | 1–2 semanas | Repositorio, esquema, caso semilla IR 2022 | El caso semilla cuadra con la matriz (USD 779.380,98 en el acta borrador) |
| 1. Producto mínimo | 4–6 semanas | Expedientes, actos y plazos, documentos con control de folios, glosas por etapa, pruebas, bitácora | La determinación IR 2023 del cliente piloto se gestiona dentro del sistema |
| 2. Defensa asistida | 4–6 semanas | Liquidación y escenarios, generador de escritos, extracción de actas con IA y verificación | Un acta nueva pasa de PDF a matriz de glosas en menos de un día |
| 3. Integración | 6–8 semanas | Torres BMS, comprobantes del SRI, cruce de bancarización, kardex | La auditoría espejo de un cliente con Torres BMS sale automática |
| 4. Escala | continua | Biblioteca de argumentos, jurisprudencia, métricas, portal del cliente, asociados | Tres casos cerrados alimentan la biblioteca |

## Etapas del procedimiento que modela el sistema

Orden de determinación → requerimientos y diligencias → acta borrador → reparos (20 días hábiles,
art. 262 RALRTI) → acta de determinación → reclamo o acción de impugnación → casación → pago o facilidades.
Los plazos de reclamo, impugnación y casación se validan con la normativa vigente antes de cargarlos.

## Caso semilla

`seed/caso_semilla_glosas.csv`: 38 glosas de una determinación de Impuesto a la Renta 2022, anonimizadas,
con su valor en el acta borrador y en el acta final. Línea base de métricas:

- Glosas a conciliación en el borrador: USD 779.380,98
- Desvanecido con reparos: USD 61.471,46 (7,9 %), todo por bancarización
- Valores finales sin confirmar: 5 glosas (páginas faltantes en la copia digital del acta final)

## Avance al 27-nov-2026 y orden de lo que sigue

Fase 1 en uso con el cliente piloto; la jurisprudencia de la fase 4 se adelantó (lista «Por conseguir», bandeja de
sentencias, contraste con buscadores externos y 45 fichas por validar). Orden acordado:

1. Feriados locales por cantón (Cuenca, Guayaquil, Quito primero); cada plazo descuenta los de su cantón.
2. Causa en vez de sentencia suelta: instancias enlazadas y decisión final.
3. Ficha ampliada: tipo de acción, estado, jueces, cuantía, objeto, actos impugnados, causal de casación, criterios por sección, jurisprudencia citada.
4. Búsqueda por texto y por significado (pgvector); precedentes sugeridos en cada glosa.
5. Exposición por glosa: monto y calificación probable/posible/remota (NIC 37).
6. Reporte de una página por patrocinado.
7. Copia nocturna a OneDrive y puerta única de archivos para migrar a la nube.

Fuentes: La Corte Dice y Lexis son radar y control; el texto viene de la fuente oficial y la ficha es propia.

## Bitácora — turno nocturno del 13-dic-2026

Hecho (en `main` y `fase-1-app`, que desde hoy son la misma rama):

- **Ramas unidas.** `main` ya tiene toda la app; un clon nuevo sale completo. Seguimos trabajando en `main`.
- **Punto 5 — Exposición por glosa (NIC 37).** Pestaña «Exposición NIC 37» en cada expediente: monto en juego por
  glosa (acta final, o borrador si el final no consta), sugerencia probable/posible/remota según la jurisprudencia de
  su causal, y la calificación que confirma el abogado, con historial y bitácora. Las aceptadas y desvanecidas salen
  aparte. Umbrales como datos (`criterio_exposicion`): 3 causas mínimas, más de 50 % en contra = probable,
  hasta 10 % = remota; un precedente obligatorio vigente decide.
- **Punto 6 — Reporte de una página por patrocinado.** Botón en la ficha del patrocinado; se imprime o guarda en PDF
  desde el navegador (A4 horizontal).
- **Punto 7 (primera parte) — Copia diaria automática.** Servicio `respaldo`: base y documentos, al arrancar y a las
  20:00, 14 copias. Carpeta en `.env` (ver `docs/RESPALDOS.md`).
- 39 pruebas automáticas pasan; la web compila.

### Pendientes nuevos

Xavier (validar):

- [ ] Umbrales de la exposición NIC 37 (3 causas, 50 %, 10 %) y la regla de que un precedente obligatorio decide.
- [ ] Calificar las glosas de IMPORTRACKMAQ en la pestaña nueva y revisar el reporte de una página antes de
      entregarlo a un cliente.
- [ ] Crear el archivo `.env` en la PC y en la Mac con la carpeta de copias (OneDrive de la firma) y comprobar con
      `docker compose logs respaldo`.
- [ ] En GitHub Desktop, en la PC y en la Mac: pasar a la rama `main` (Fetch, luego Current branch → main).
- [ ] Siguen: feriados 2023 y 2025, 45 fichas por validar, consulta a La Corte Dice.

Desarrollo (siguiente sesión):

- [ ] Exposición en impuesto, no solo en base: tarifa de IR del contribuyente, intereses y recargo del 20 %, como
      datos con vigencia (requiere validar tarifas y tasas de interés trimestrales).
- [ ] Exposición en el Panel de la firma (total probable y posible de todos los patrocinados) y en el Excel de glosas.
- [ ] Punto 4 — búsqueda por significado (pgvector): requiere la imagen de PostgreSQL con pgvector y un modelo de
      embeddings que corra en infraestructura propia (regla de confidencialidad); decidir el modelo.
- [ ] Punto 7 (segunda parte) — base en la nube (Railway) y «puerta única» de archivos, para dejar de pasar la base
      entre la Mac y la PC.
- [ ] Fase 2: generador de escritos y lectura de actas con IA (PDF → matriz de glosas en menos de un día).

Orden en la PC (no es código):

- [ ] Mover Torres BMS y la Management School fuera de OneDrive, como Torres TDS.
- [ ] Borrar `OneDrive\Torres-TDS\traslado` del OneDrive personal.
- [ ] Decidir si se ordenan las dos carpetas `.dimmData` (borradores de DIMM: no borrar).
