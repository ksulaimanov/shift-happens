# Один образ: frontend собирается на стадии сборки, финальный образ — только
# Python (без Node) — собранный dist раздаёт scripts/serve_frontend.py, тем же
# приёмом, что офлайн-путь run.sh. Топология как у run.sh: backend на 0.0.0.0:8000,
# frontend на 0.0.0.0:5173, SSE фронта идёт напрямую на :8000 (см.
# frontend/src/hooks/useLiveEvents.ts — прокси буферизует потоковые ответы).

FROM node:20-slim AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY data/ data/
COPY scripts/ scripts/
COPY --from=frontend-build /app/frontend/dist frontend/dist

COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

ENV DEMO_TODAY=2026-12-10
ENV BACKEND_PORT=8000
ENV FRONT_PORT=5173
# Том для БД: scripts/docker-entrypoint.sh симлинкует backend/shift_happens.db
# сюда, чтобы данные переживали пересборку образа (код backend/app не трогаем).
VOLUME ["/app/data/db"]

EXPOSE 8000 5173

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1

ENTRYPOINT ["/app/docker-entrypoint.sh"]
