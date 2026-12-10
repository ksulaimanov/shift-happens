#!/usr/bin/env bash
# Запуск демо одной командой: бэкенд (uvicorn) + собранный фронт (vite preview).
# Переменные: BACKEND_PORT (8000), FRONT_PORT (5173), RESET=1 (сбросить БД к исходному состоянию).
# Ctrl+C останавливает оба процесса.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONT_PORT="${FRONT_PORT:-5173}"
VENV="$ROOT/backend/.venv"

die() { echo "ОШИБКА: $*" >&2; exit 1; }
warn() { echo "ПРЕДУПРЕЖДЕНИЕ: $*" >&2; }
info() { echo "==> $*"; }

BACK_PID=""
FRONT_PID=""
cleanup() {
  trap - INT TERM EXIT
  [ -z "$BACK_PID" ] && exit 1
  echo
  info "Останавливаю сервисы..."
  [ -n "$FRONT_PID" ] && kill "$FRONT_PID" 2>/dev/null
  [ -n "$BACK_PID" ] && kill "$BACK_PID" 2>/dev/null
  wait 2>/dev/null
  info "Остановлено."
  exit 0
}
trap cleanup INT TERM EXIT

# Свободен ли порт ($PY задаётся ниже, до вызова port_busy он уже определён)
port_busy() {
  "$PY" -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); sys.exit(0 if s.connect_ex(('127.0.0.1', int(sys.argv[1])))==0 else 1)" "$1" 2>/dev/null
}

wait_http() { # url, секунды
  for _ in $(seq 1 "$2"); do
    "$PY" -c "import urllib.request,sys; urllib.request.urlopen(sys.argv[1], timeout=1)" "$1" 2>/dev/null && return 0
    sleep 1
  done
  return 1
}

# --- проверки окружения ---
# PY ищется в порядке: python3, python; "-c import sys" отбрасывает команду,
# если она на PATH, но не исполняется (битый шим/алиас).
PY=""
for cand in python3 python; do
  if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import sys" >/dev/null 2>&1; then
    PY="$cand"
    break
  fi
done
[ -n "$PY" ] || die "не найден Python. Установите Python 3.11+ и повторите запуск."
command -v node >/dev/null && command -v npm >/dev/null || die "не найдены node/npm. Установите Node.js 20+ и повторите запуск."

PY_VERSION="$("$PY" --version 2>&1)"
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null \
  || die "нужен Python 3.11 или новее, у вас обнаружен ${PY_VERSION:-неизвестно}. Обновите Python и запустите снова."

NODE_VERSION="$(node --version 2>/dev/null | sed 's/^v//')"
node -e 'process.exit(parseInt(process.versions.node) >= 20 ? 0 : 1)' 2>/dev/null \
  || die "нужен Node.js 20 или новее, у вас обнаружен ${NODE_VERSION:-неизвестно}. Обновите Node.js и запустите снова."

for p in "$BACKEND_PORT" "$FRONT_PORT"; do
  port_busy "$p" && die "порт $p уже занят. Остановите процесс (lsof -i :$p) или задайте другой: BACKEND_PORT=... FRONT_PORT=... ./run.sh"
done
[ "$BACKEND_PORT" != "8000" ] && warn "фронт проксирует /api и /auth на порт 8000 (frontend/vite.config.ts); при BACKEND_PORT=$BACKEND_PORT вход с фронта работать не будет."

# --- бэкенд: окружение и зависимости ---
VENVPY="$VENV/bin/python"
if [ ! -x "$VENVPY" ]; then
  info "Создаю виртуальное окружение backend/.venv..."
  "$PY" -m venv "$VENV" || die "не удалось создать backend/.venv."
fi
# Дальше везде используем $PY — теперь это python из venv, а не системный.
PY="$VENVPY"
deps_ok() { "$PY" -c "import fastapi, uvicorn, sqlalchemy, openpyxl, multipart" 2>/dev/null; }
if deps_ok; then
  info "Зависимости бэкенда уже установлены."
else
  info "Устанавливаю зависимости бэкенда (нужен интернет)..."
  "$PY" -m pip install -q -r "$ROOT/backend/requirements.txt" || warn "pip install завершился с ошибкой."
  deps_ok || die "зависимости бэкенда не установлены. Подключитесь к интернету и повторите запуск."
fi

# --- БД ---
if [ "${RESET:-}" = "1" ]; then
  info "RESET=1: сбрасываю БД к исходному состоянию..."
  "$PY" "$ROOT/scripts/reset_demo.py" || die "не удалось сбросить БД."
else
  info "Загружаю исходные данные в БД (повторный запуск безопасен)..."
  (cd "$ROOT/backend" && "$PY" seed.py) || {
    [ -f "$ROOT/backend/shift_happens.db" ] && warn "seed не выполнен, продолжаю с существующей БД." || die "не удалось создать БД (seed.py)."
  }
fi

# --- запуск бэкенда ---
info "Запускаю бэкенд на 0.0.0.0:$BACKEND_PORT (лог: backend.log)..."
(cd "$ROOT/backend" && exec "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" >"$ROOT/backend.log" 2>&1) &
BACK_PID=$!
wait_http "http://127.0.0.1:$BACKEND_PORT/health" 30 || die "бэкенд не запустился за 30 секунд, см. backend.log"

# --- фронтенд ---
cd "$ROOT/frontend" || die "нет каталога frontend."

# Офлайн-путь: npm-зависимостей нет (например, принесли только папку dist без
# интернета), но готовая сборка уже есть — раздаём её встроенным сервером
# Python без Node вообще. Это запасной путь, основной — dev/build ниже.
if [ ! -d node_modules ] && [ -f dist/index.html ]; then
  info "node_modules нет, но frontend/dist уже собран — раздаю готовую сборку без npm (офлайн-режим)."
  STATIC_SERVER_PY=$(cat <<'PYEOF'
import http.server, socketserver, urllib.request, urllib.error, sys, os

port = int(sys.argv[1])
backend = sys.argv[2]
os.chdir(sys.argv[3])

class Handler(http.server.SimpleHTTPRequestHandler):
    def _proxy(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        req = urllib.request.Request(backend + self.path, data=body, method=method)
        for h in ("Authorization", "Content-Type"):
            if h in self.headers:
                req.add_header(h, self.headers[h])
        try:
            resp = urllib.request.urlopen(req)
            status = resp.status
        except urllib.error.HTTPError as e:
            resp = e
            status = e.code
        self.send_response(status)
        for k, v in resp.headers.items():
            if k.lower() not in ("transfer-encoding", "connection"):
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(resp.read())

    def do_GET(self):
        if self.path.startswith("/api") or self.path.startswith("/auth"):
            self._proxy("GET")
        else:
            super().do_GET()

    def do_POST(self):
        self._proxy("POST")

    def do_PATCH(self):
        self._proxy("PATCH")

    def do_DELETE(self):
        self._proxy("DELETE")

    def log_message(self, fmt, *args):
        pass

class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    # Один клиент с зависшим потоковым /api-запросом не должен блокировать
    # остальных — однопоточный TCPServer именно так и делал.
    allow_reuse_address = True
    daemon_threads = True

with Server(("0.0.0.0", port), Handler) as httpd:
    httpd.serve_forever()
PYEOF
)
  info "Запускаю фронт на 0.0.0.0:$FRONT_PORT статическим сервером Python (лог: frontend.log)..."
  "$PY" -c "$STATIC_SERVER_PY" "$FRONT_PORT" "http://127.0.0.1:$BACKEND_PORT" "$ROOT/frontend/dist" \
    >"$ROOT/frontend.log" 2>&1 &
  FRONT_PID=$!
else
  if [ ! -d node_modules ]; then
    info "Устанавливаю npm-зависимости (нужен интернет)..."
    npm install || warn "npm install завершился с ошибкой."
    [ -d node_modules ] || die "node_modules не установлены. Подключитесь к интернету и повторите запуск."
  else
    info "npm-зависимости уже установлены."
  fi
  info "Собираю фронт (npm run build)..."
  if ! npm run build >"$ROOT/frontend-build.log" 2>&1; then
    if [ -d dist ]; then
      warn "сборка фронта не удалась (frontend-build.log), использую предыдущую сборку dist."
    else
      tail -n 20 "$ROOT/frontend-build.log"
      die "сборка фронта не удалась и готовой сборки dist нет."
    fi
  fi

  info "Запускаю фронт на 0.0.0.0:$FRONT_PORT (лог: frontend.log)..."
  ./node_modules/.bin/vite preview --host 0.0.0.0 --port "$FRONT_PORT" --strictPort >"$ROOT/frontend.log" 2>&1 &
  FRONT_PID=$!
fi
wait_http "http://127.0.0.1:$FRONT_PORT/" 30 || die "фронт не запустился за 30 секунд, см. frontend.log"

# --- адрес для телефонов ---
# Исключаем docker/виртуальные интерфейсы (docker0, br-*, veth*, tun*, tap*, virbr*),
# иначе на машине с Docker/VPN можно напечатать адрес из docker-сети вместо Wi-Fi.
LAN_IP=""
case "$(uname -s)" in
  Darwin) for i in en0 en1 en2; do LAN_IP="$(ipconfig getifaddr "$i" 2>/dev/null)"; [ -n "$LAN_IP" ] && break; done ;;
  *)
    if command -v ip >/dev/null 2>&1; then
      LAN_IP="$(ip -4 -o addr show scope global up 2>/dev/null \
        | awk '{print $2, $4}' \
        | grep -Ev '^(docker[0-9]*|br-[0-9a-f]+|veth[0-9a-f]*|tun[0-9]*|tap[0-9]*|virbr[0-9]*) ' \
        | awk '{print $2}' | cut -d/ -f1 | head -n1)"
    fi
    if [ -z "$LAN_IP" ]; then
      LAN_IP="$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -Ev '^(172\.(1[6-9]|2[0-9]|3[01])\.|127\.)' | head -n1)"
    fi
    ;;
esac
echo
echo "Демо запущено."
echo "  На ноутбуке:  http://localhost:$FRONT_PORT"
if [ -n "$LAN_IP" ]; then
  echo "  С телефонов:  http://$LAN_IP:$FRONT_PORT  (телефон в той же Wi-Fi сети)"
else
  warn "IP ноутбука определить не удалось: подключитесь к Wi-Fi и узнайте IP вручную (см. docs/demo.md)."
fi
echo "Остановить: Ctrl+C"

while kill -0 "$BACK_PID" 2>/dev/null && kill -0 "$FRONT_PID" 2>/dev/null; do sleep 2; done
warn "один из сервисов завершился неожиданно, см. backend.log и frontend.log."
