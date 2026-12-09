"""In-memory pub/sub для SSE (`GET /api/events`). Контракт — docs/api-new.md.

Большинство роутеров — синхронные `def`-эндпоинты, которые FastAPI выполняет
в threadpool, поэтому publish() вызывается из "чужого" для event loop потока.
asyncio.Queue не потокобезопасен для put() из другого потока (нет гарантии,
что слушатель проснётся) — здесь вместо неё обычный queue.Queue (thread-safe
по конструкции) плюс asyncio.to_thread() на стороне чтения в events-роутере,
чтобы не блокировать event loop на синхронном queue.get().

Шина работает только в одном процессе uvicorn — это и так единственный режим
запуска в run.sh/run.bat (см. контракт), отдельная синхронизация между
процессами/воркерами не нужна.
"""

from __future__ import annotations

import json
import queue
import threading
from dataclasses import dataclass, field

Event = tuple[str, str]  # (event_type, json-сериализованный payload)


@dataclass
class Subscriber:
    # None — подписчик видит события всех лагерей (роль manager).
    camp: str | None
    inbox: "queue.Queue[Event]" = field(default_factory=queue.Queue)


_subscribers: list[Subscriber] = []
_lock = threading.Lock()


def subscribe(camp: str | None) -> Subscriber:
    sub = Subscriber(camp=camp)
    with _lock:
        _subscribers.append(sub)
    return sub


def unsubscribe(sub: Subscriber) -> None:
    with _lock:
        if sub in _subscribers:
            _subscribers.remove(sub)


def publish(event_type: str, camp: str | None, payload: dict) -> None:
    """camp=None у события — рассылка во все лагеря (например, demo_reset);
    иначе получают подписчики с тем же camp либо camp=None у самого
    подписчика (manager видит оба лагеря)."""
    data = json.dumps(payload, default=str, ensure_ascii=False)
    with _lock:
        targets = list(_subscribers)
    for sub in targets:
        if camp is None or sub.camp is None or sub.camp == camp:
            sub.inbox.put((event_type, data))


def _reset_for_tests() -> None:
    """Только для тестов: очистить список подписчиков между кейсами, если
    тест не делает unsubscribe() сам."""
    with _lock:
        _subscribers.clear()
