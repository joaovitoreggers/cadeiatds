#!/bin/sh
set -e

echo "==> Aguardando PostgreSQL..."
# Se DB_HOST não for definido, pula (permite rodar com SQLite em dev).
if [ -n "$DB_HOST" ]; then
  # Tenta conectar até 30x (~30s) antes de desistir.
  for i in $(seq 1 30); do
    if python -c "
import os, socket
s = socket.socket()
s.settimeout(2)
try:
    s.connect((os.environ['DB_HOST'], int(os.environ.get('DB_PORT','5432'))))
    s.close()
    print('ok')
except Exception:
    raise SystemExit(1)
" >/dev/null 2>&1; then
      echo "    PostgreSQL respondeu."
      break
    fi
    echo "    tentativa $i/30..."
    sleep 1
    [ "$i" = "30" ] && { echo "TIMEOUT aguardando PostgreSQL."; exit 1; }
  done
fi

echo "==> Aplicando migrações..."
python manage.py migrate --noinput

# collectstatic (re)gera o manifesto usado por Whitenoise/Manifest storage.
# É idempotente e barato (~135 arquivos) — roda sempre, evita manifesto
# ausente/desatualizado se staticfiles/ for montado por volume externo.
echo "==> Coletando estáticos..."
python manage.py collectstatic --noinput

echo "==> Subindo gunicorn..."
exec gunicorn cadeia_tds.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --access-logfile - \
  --error-logfile -