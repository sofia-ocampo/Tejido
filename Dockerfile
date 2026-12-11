FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ENTORNO=produccion DB_PATH=/app/data/app.db \
    UPLOADS_PATH=/app/data/uploads
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY migrations ./migrations
# La semilla de demostración local (data/seed.sql, contraseña publicada) no entra en la imagen.
# En el servidor, /app/data es el disco persistente: base y fotos (D-047).
RUN mkdir -p /app/data
EXPOSE 8000
# PORT lo fija el proveedor (Render usa 10000); detrás de su proxy HTTPS (D-066).
CMD ["sh", "-c", "python -m app.preparar && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
