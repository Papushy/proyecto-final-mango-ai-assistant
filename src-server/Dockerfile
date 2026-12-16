# La misma versión de Python que el entorno local. Para actualizar, cambia la
# etiqueta y el digest a la vez (docker pull y docker image inspect).
FROM python:3.12.10-slim-bookworm@sha256:fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# La carpeta de la base pertenece al usuario antes de montar el volumen encima.
RUN useradd --create-home --uid 1000 mango \
    && mkdir -p /app/app/database/data \
    && chown mango:mango /app/app/database/data

COPY requirements.txt .

EXPOSE 8000

# Desarrollo: dependencias y pytest; el código llega montado.
FROM base AS dev
RUN pip install -r requirements.txt
USER mango
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "/app/app"]

# Despliegue (etapa por defecto): sin pytest y con el código copiado.
FROM base AS runtime
RUN grep -v '^pytest' requirements.txt > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt
COPY main.py .
COPY app ./app
USER mango
# 0.0.0.0 es la red del contenedor: en el anfitrión, compose publica el puerto
# solo en 127.0.0.1.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
