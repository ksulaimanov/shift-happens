"""Зависимости FastAPI для аутентификации/авторизации.

Используются роутерами расселения и спорта: Depends(get_current_user) или
Depends(require_role("commandant", "manager")) и т. п.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth_token import InvalidTokenError, decode_token
from app.db import get_db
from app.models import User

bearer_scheme = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    try:
        payload = decode_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    user = db.query(User).filter(User.tabno == payload.get("tabno")).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Пользователь не найден")
    return user


def require_role(*roles: str):
    """Depends(require_role("commandant", "manager")) — иначе 403."""

    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail=f"Требуется роль: {', '.join(roles)}")
        return user

    return dependency
