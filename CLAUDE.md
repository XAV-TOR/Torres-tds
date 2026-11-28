# torres-tds — reglas del proyecto

Torres TDS (Tax Defense Suite): gestión de casos tributarios y defensa técnica de Torres Business & Law Firm S.A.S.
Producto hermano de Torres BMS (`XAV-TOR/torres-erp`): mismas convenciones, mismo stack y misma marca.

- Dueño de producto y validación jurídica y tributaria: Xavier Torres.
- Desarrollo: Claude, en sesiones que retoman desde este repositorio.
- Hoja de ruta: https://claude.ai/artifact/WNVWbnsrsJCeE6H5mDT7n6 (resumen en `docs/HOJA_DE_RUTA.md`).

## Decisiones tomadas

- Un solo repositorio con dos carpetas: `backend/` (API) y `web/` (pantallas), como Torres BMS. Una sola imagen de
  Docker compila la web y la sirve junto con la API.
- Stack: PostgreSQL 16 + Python (FastAPI) + React con Vite y TypeScript.
- Migraciones SQL numeradas en `db/` (`001_nucleo.sql`, `002_...`), aplicadas por la app al arrancar.
- Idioma del dominio: español, con los nombres que usa el abogado tributario ecuatoriano (glosa, acta borrador,
  reparos, reclamo, casilla, cuadro, folio).

- La empresa es la unidad de la relación: en pantalla se llama «Patrocinado» y sus expedientes cuelgan de ella;
  en la base sigue siendo `cliente`, la misma ficha que usará Torres BMS.
- Precedentes: el texto se toma de la fuente oficial (SATJE, Registro Oficial) y la ficha es propia. La Corte Dice
  Tributaria se usa solo como buscador con la cuenta de Xavier: sus términos prohíben la extracción masiva.

## Reglas que no se negocian

1. La glosa es un solo registro con un valor por etapa (`glosa_valor`); nunca se copia de un acta a otra.
2. Todo cambio queda en bitácora (`registro_cambio`): quién, cuándo, valor anterior y nuevo.
3. Plazos, feriados, tasas de interés y recargos son DATOS con fecha de vigencia, nunca constantes en el código.
4. Ninguna cifra extraída por OCR o IA llega a un escrito sin verificación humana contra la imagen.
5. Cada documento cargado guarda su huella SHA-256 y su control de folios (páginas declaradas, reales,
   faltantes y duplicadas).
6. Montos en `numeric(18,2)`; jamás float.

## Seguridad y confidencialidad

- Ningún documento real de clientes en Git: PDF, XML y datos de expedientes viven en almacenamiento local cifrado.
- La lectura de actas (OCR e IA) corre en infraestructura propia; los expedientes no salen de la firma.
- Permisos por expediente y registro de accesos.

## Interfaz

Todos los sistemas de la firma se ven igual (regla de Xavier, 28-nov-2026): se copian los valores de Servicios
Tributarios (front-torres-roxium): menú lateral claro con íconos y azul Torres sólido en lo seleccionado, tablas con la
fila marcada en azul claro y barra azul, tarjetas con sombra suave, letra Source Sans 3 en el texto y Cormorant
Garamond en los títulos (archivos locales en web/public/fonts). Colores de marca: azul #004987, gris #76777A y blanco;
verde y rojo solo como colores de estado. Los entregables en Excel siguen el manual de marca: Century Gothic en
títulos y Calibri en el texto.
