"""Конфигурация через переменные окружения."""

from __future__ import annotations

import os
from datetime import date

DEFAULT_DEMO_TODAY = date(2026, 12, 10)


def get_demo_today() -> date:
    """"Сегодня" для системы — демо-данные зафиксированы на 10.12.2026,
    переопределяется переменной окружения DEMO_TODAY (YYYY-MM-DD)."""
    raw = os.environ.get("DEMO_TODAY")
    if not raw:
        return DEFAULT_DEMO_TODAY
    return date.fromisoformat(raw)
