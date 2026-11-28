# Imagen única: compila la web (React) y la sirve junto con la API (FastAPI), como Torres BMS.
# Variables: TORRES_TDS_DB (obligatoria), PORT (por defecto 8000).

FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
# poppler y tesseract (con español) para leer las actas escaneadas
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils tesseract-ocr tesseract-ocr-spa \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TORRES_TDS_WEB=/app/web/dist TORRES_TDS_MIGRACIONES=/app/db \
    TORRES_TDS_EXPEDIENTES=/expedientes TORRES_TDS_JURISPRUDENCIA=/jurisprudencia TORRES_TDS_SEMILLA=/app/seed/caso_semilla_glosas.csv
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY db/ db/
COPY seed/ seed/
COPY --from=web /web/dist web/dist
# /expedientes guarda los PDF de los clientes (volumen propio: no va en la imagen ni en Git)
RUN useradd --create-home tds && mkdir -p /expedientes /jurisprudencia && chown -R tds /app /expedientes /jurisprudencia
USER tds
WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "python -m torres_tds.api.migrar && python -m torres_tds.plazos.recalcular && python -m torres_tds.semilla.caso && uvicorn torres_tds.api.app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
