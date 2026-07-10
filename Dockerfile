FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=cadeia_tds.settings

WORKDIR /app

# libpq-dev já não é necessário com psycopg[binary], mas build-essential
# pode ser útil para wheels de fallback. Mantemos mínimo para imagem leve.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Instala dependências Python primeiro (cache de camada).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código do projeto.
COPY . .

# Coleta estáticos — já no build, para não repetir a cada boot.
RUN python manage.py collectstatic --noinput || true

# Entrypoint: aguarda o Postgres, aplica migrações e sobe o gunicorn.
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 8000

CMD ["/entrypoint.sh"]