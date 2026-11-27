# syntax=docker/dockerfile:1
# FONPESCA — Inventario y Trazabilidad de Motores Parsun
FROM python:3.12-slim

# tzdata es necesario para que TZ=America/Caracas funcione en el contenedor
# y en las marcas de tiempo locales de SQLite.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=America/Caracas \
    PARSUN_DB=/datos/parsun.db

WORKDIR /opt/fonpesca

# Instalar dependencias antes de copiar el código para aprovechar la caché de capas
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copiar aplicación y scripts SQL
COPY app ./app
COPY sql ./sql

# Crear /datos y copiar la base de datos semilla.
# Docker solo copia el contenido inicial al volumen parsun_datos si está vacío.
RUN mkdir -p /datos
COPY parsun.db /datos/parsun.db

EXPOSE 8081

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8081/health', timeout=4)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8081"]