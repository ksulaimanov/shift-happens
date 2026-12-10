"""Статический сервер для собранного frontend/dist с прокси /api и /auth на бэкенд.

Тот же приём, что офлайн-путь в run.sh (там он встроен as heredoc для
случая "node_modules нет, но dist уже собран") — здесь вынесен в отдельный
скрипт для Docker-образа, где Node в финальной стадии нет вообще: бэкенд
отдаёт SSE и обычные ответы, этот сервер просто раздаёт dist и прозрачно
проксирует /api и /auth, включая потоковые ответы (SSE слушатель фронта
всё равно подключается напрямую на :8000, см. frontend/src/hooks/useLiveEvents.ts
— сюда это не попадает).

Запуск: python3 serve_frontend.py <порт> <http://backend-host:порт> <папка dist>
"""

import http.server
import os
import socketserver
import sys
import urllib.error
import urllib.request

port = int(sys.argv[1])
backend = sys.argv[2]
os.chdir(sys.argv[3])


class Handler(http.server.SimpleHTTPRequestHandler):
    def _proxy(self, method: str) -> None:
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

    def do_GET(self) -> None:
        if self.path.startswith("/api") or self.path.startswith("/auth"):
            self._proxy("GET")
        else:
            super().do_GET()

    def do_POST(self) -> None:
        self._proxy("POST")

    def do_PATCH(self) -> None:
        self._proxy("PATCH")

    def do_DELETE(self) -> None:
        self._proxy("DELETE")

    def log_message(self, fmt, *args) -> None:
        pass


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    # Один клиент с открытым потоковым /api-запросом (например, старая вкладка,
    # у которой SSE почему-то идёт через этот прокси, а не напрямую на :8000)
    # не должен блокировать остальных — однопоточный TCPServer именно так и делал.
    allow_reuse_address = True
    daemon_threads = True


with Server(("0.0.0.0", port), Handler) as httpd:
    httpd.serve_forever()
