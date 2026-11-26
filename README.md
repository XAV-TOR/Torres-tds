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

- **Fase 0 (hecha):** esquema base, caso semilla anonimizado, hoja de ruta.
- **Fase 1 (en curso, rama `fase-1-app`):** API y pantalla con expedientes, glosas por etapa e indicadores; control de
  folios de actas escaneadas (lee «Página X de N», detecta hojas faltantes, lotes duplicados y páginas que hay que
  verificar a mano) con huella SHA-256 y texto OCR por página.

## Levantar todo con Docker

```bash
docker compose up -d --build        # base de datos + aplicación en http://localhost:8001
```

Al arrancar, la app aplica las migraciones y carga el caso semilla. La documentación de la API queda en
http://localhost:8001/api/docs. Puertos distintos a los de Torres BMS (8001 y 5433) para que ambos corran a la vez.

## Pruebas

```bash
cd backend
pytest                                                      # control de folios (sin base de datos)
TORRES_TDS_DB_PRUEBAS=postgresql://torres:torres_local_dev@localhost:5433/postgres pytest   # + migraciones y caso semilla
```

## Reglas

- **Ningún documento real de clientes en Git.** Los PDF y datos de expedientes viven en almacenamiento local cifrado.
- Ninguna cifra extraída por OCR o IA entra a un escrito sin verificación humana contra la imagen.
- Un módulo por rama y por pull request; las pruebas usan el caso semilla.
