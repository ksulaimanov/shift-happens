"""Единый формат ошибок новых эндпоинтов (заявки, уведомления, admin):
{"code": "...", "message": "по-русски"}.

Старые роутеры (allocation/approvals/occupancy/sport) используют обычный
HTTPException(detail=str) и их ответ не меняется — этот контракт только для
новых модулей, чтобы не трогать то, что уже используется фронтендом.
"""

from __future__ import annotations

from fastapi import HTTPException


class ApiError(HTTPException):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(status_code=status_code, detail={"code": code, "message": message})
