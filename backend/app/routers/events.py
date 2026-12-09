"""SSE-поток живых событий (`GET /api/events?token=`). Контракт — docs/api-new.md.

`EventSource` в браузере не умеет слать заголовки — токен передаётся в query,
поэтому здесь НЕ используется `Depends(get_current_user)`/`HTTPBearer`:
токен разбирается вручную через `app.auth_token.decode_token`. Сессия БД
по-прежнему берётся через `Depends(get_db)` — это не связано с заголовками
авторизации и обычный тестовый `dependency_overrides[get_db]` продолжает
работать.
"""

from __future__ import annotations

import asyncio
import queue as pyqueue

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.auth_token import InvalidTokenError, decode_token
from app.db import get_db
from app.errors import ApiError
from app.models import User
from app.services.events import Subscriber, subscribe, unsubscribe

router = APIRouter(prefix="/api", tags=["events"])

HEARTBEAT_SECONDS = 15


async def _event_stream(sub: Subscriber):
    try:
        while True:
            try:
                event_type, data = await asyncio.to_thread(sub.inbox.get, True, HEARTBEAT_SECONDS)
                yield f"event: {event_type}\ndata: {data}\n\n"
            except pyqueue.Empty:
                yield ": ping\n\n"
    finally:
        unsubscribe(sub)


@router.get("/events")
async def stream_events(
    token: str = Query(...),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    try:
        payload = decode_token(token)
    except InvalidTokenError as exc:
        raise ApiError(401, "INVALID_TOKEN", "Неверный или просроченный токен") from exc

    user = db.query(User).filter(User.tabno == payload.get("tabno")).first()
    if user is None:
        raise ApiError(401, "INVALID_TOKEN", "Пользователь не найден")

    # manager не привязан к лагерю — видит события обоих; остальные роли — только свой.
    camp = None if user.role == "manager" else user.camp
    sub = subscribe(camp)
    return StreamingResponse(_event_stream(sub), media_type="text/event-stream")
