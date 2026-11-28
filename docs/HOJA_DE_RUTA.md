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
