FROM python:3.14-slim

# Hora de Colombia: las capturas y las ventanas de las alertas usan la hora local.
# Las capturas las programa GitHub Actions; el tablero lo muestra en "Próxima captura".
ENV TZ=America/Bogota \
    PRICETRAIL_CAPTURE_SCHEDULE="GitHub Actions · 8:00, 14:00 y 20:00" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Al arrancar se reconstruye la base de datos desde config/ y data/captures
# (sin internet) y luego se sirve la aplicación con gunicorn.
CMD ["sh", "-c", "python main.py rebuild && exec gunicorn --workers 1 --threads 4 --bind 0.0.0.0:${PORT:-8000} wsgi:app"]
