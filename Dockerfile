# syntax=docker/dockerfile:1.7

# Stage 1 — build the React SPA with Vite.
FROM node:20-alpine AS frontend
WORKDIR /build
COPY frontend/aquasenseAI/package*.json ./
RUN npm ci
COPY frontend/aquasenseAI/ ./
RUN npm run build

# Stage 2 — runtime: FastAPI + Uvicorn serving the prebuilt SPA.
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# System libraries needed by matplotlib (freetype, libpng), reportlab (jpeg),
# and fontconfig for chart text rendering. curl is included for container healthchecks.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libfreetype6 \
        libjpeg62-turbo \
        libpng16-16 \
        fontconfig \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY Backend/ /app/Backend/
COPY --from=frontend /build/dist /app/frontend/aquasenseAI/dist

# Backend/main.py resolves the SPA via __file__.parent.parent, so we must
# run uvicorn from inside /app/Backend for that relative path to land on /app.
WORKDIR /app/Backend

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
