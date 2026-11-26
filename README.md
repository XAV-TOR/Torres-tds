# torres-tds

**Torres TDS — Tax Defense Suite.** Sistema de gestión de casos tributarios y defensa técnica de Torres Business & Law Firm.
Hermano de Torres BMS (`XAV-TOR/torres-erp`): mismo stack, misma marca y, más adelante, mismos usuarios y clientes.

## Qué resuelve

Cada glosa del SRI con su prueba, su plazo, su responsable y su resultado, trazable desde la orden de
determinación hasta la sentencia o el pago.

## Stack

Igual que Torres BMS: Python (FastAPI) + PostgreSQL 16 + React con Vite y TypeScript, todo con Docker Compose.
La lectura de actas (control de folios, OCR y extracción) corre en local; los expedientes no salen de la firma.

## Estado

- **Fase 0 (en curso):** esquema base (`db/001_nucleo.sql`), caso semilla anonimizado (`seed/`), hoja de ruta (`docs/`).

## Levantar la base de datos

```bash
docker compose up -d       # PostgreSQL 16 en el puerto 5433, con el esquema cargado
```

## Reglas

- **Ningún documento real de clientes en Git.** Los PDF y datos de expedientes viven en almacenamiento local cifrado.
- Ninguna cifra extraída por OCR o IA entra a un escrito sin verificación humana contra la imagen.
- Un módulo por rama y por pull request; las pruebas usan el caso semilla.
