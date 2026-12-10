#!/usr/bin/env bash
# Сохранить собранный образ в tar для переноса на машину без интернета.
# Использование:
#   ./scripts/docker-save.sh            # собрать образ и сохранить shift-happens-image.tar
# На целевой машине (офлайн):
#   docker load -i shift-happens-image.tar
#   docker compose up   # без --build — образ уже загружен
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "==> Собираю образ shift-happens:latest..."
docker compose build

echo "==> Сохраняю в shift-happens-image.tar (это может занять минуту)..."
docker save shift-happens:latest -o shift-happens-image.tar

echo "==> Готово: $ROOT/shift-happens-image.tar ($(du -h shift-happens-image.tar | cut -f1))"
echo "На машине без интернета: docker load -i shift-happens-image.tar && docker compose up"
