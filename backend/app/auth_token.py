"""Подписанный токен без внешних зависимостей: base64url(payload).hmac.

Выдаётся в /auth/login, проверяется в app.dependencies.get_current_user().
Не JWT-стандарт, но та же идея (payload + подпись + exp) — для хакатон-
масштаба этого достаточно и не добавляет новую зависимость.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

SECRET_KEY = os.environ.get("AUTH_SECRET_KEY", "shift-happens-dev-secret")
TOKEN_TTL_SECONDS = 12 * 60 * 60  # 12 часов


class InvalidTokenError(Exception):
    pass


def _sign(payload_b64: bytes) -> str:
    return hmac.new(SECRET_KEY.encode(), payload_b64, hashlib.sha256).hexdigest()


def create_token(tabno: str, role: str, camp: str | None) -> str:
    payload = {"tabno": tabno, "role": role, "camp": camp, "exp": int(time.time()) + TOKEN_TTL_SECONDS}
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode())
    signature = _sign(payload_b64)
    return f"{payload_b64.decode()}.{signature}"


def decode_token(token: str) -> dict:
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError as exc:
        raise InvalidTokenError("некорректный формат токена") from exc

    if not hmac.compare_digest(_sign(payload_b64.encode()), signature):
        raise InvalidTokenError("неверная подпись токена")

    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode()))
    except Exception as exc:
        raise InvalidTokenError("не удалось разобрать токен") from exc

    if payload.get("exp", 0) < time.time():
        raise InvalidTokenError("токен истёк")

    return payload
