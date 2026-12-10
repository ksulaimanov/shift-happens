#!/bin/sh
# Точка входа образа: та же топология, что run.sh (backend :8000, frontend :5173),
# но без Node — frontend/dist уже собран на стадии сборки, раздаёт его
# scripts/serve_frontend.py. RESET=1 сбрасывает БД к исходному состоянию при
# каждом старте контейнера (удобно для повторных показов жюри).
set -e

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONT_PORT="${FRONT_PORT:-5173}"
DB_DIR=/app/data/db
DB_FILE="$DB_DIR/shift_happens.db"

mkdir -p "$DB_DIR"
# backend/app/db.py ничего не знает про /app/data/db — его DEFAULT_DB_PATH
# всегда backend/shift_happens.db. Симлинк переносит реальный файл в volume,
# не трогая код backend/app.
if [ ! -e /app/backend/shift_happens.db ]; then
  ln -s "$DB_FILE" /app/backend/shift_happens.db
fi

cd /app/backend
if [ "$RESET" = "1" ] || [ ! -f "$DB_FILE" ]; then
  echo "==> Сбрасываю БД к исходному состоянию (RESET=$RESET, файл БД: $([ -f "$DB_FILE" ] && echo существует || echo отсутствует))..."
  python3 /app/scripts/reset_demo.py
else
  echo "==> БД уже существует, повторный seed безопасен..."
  python3 seed.py
fi

echo "==> Запускаю бэкенд на 0.0.0.0:$BACKEND_PORT..."
uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" &
BACK_PID=$!

for _ in $(seq 1 30); do
  python3 -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:$BACKEND_PORT/health', timeout=1)" 2>/dev/null && break
  sleep 1
done

echo "==> Запускаю фронт на 0.0.0.0:$FRONT_PORT (scripts/serve_frontend.py)..."
cd /app
python3 scripts/serve_frontend.py "$FRONT_PORT" "http://127.0.0.1:$BACKEND_PORT" /app/frontend/dist &
FRONT_PID=$!

trap 'echo "==> Останавливаю..."; kill "$BACK_PID" "$FRONT_PID" 2>/dev/null; wait; exit 0' INT TERM

# `wait -n` — баш-specific, /bin/sh в python:3.12-slim (dash) его не умеет;
# портируемый опрос, как в хвосте run.sh.
while kill -0 "$BACK_PID" 2>/dev/null && kill -0 "$FRONT_PID" 2>/dev/null; do
  sleep 2
done
echo "==> Один из процессов завершился, останавливаю контейнер."
kill "$BACK_PID" "$FRONT_PID" 2>/dev/null
exit 1
