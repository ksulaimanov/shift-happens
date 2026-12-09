"""Вход по табельному номеру + PIN (см. backend/seed.py: TEST_USERS)."""

from __future__ import annotations

import hashlib

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth_token import create_token
from app.db import get_db
from app.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    tabno: str
    pin: str


class LoginResponse(BaseModel):
    tabno: str
    fio: str
    role: str
    camp: str | None  # None только у manager — видит оба лагеря
    access_token: str
    token_type: str = "bearer"


def _hash_pin(pin: str) -> str:
    return hashlib.sha256(pin.encode()).hexdigest()


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = db.query(User).filter(User.tabno == payload.tabno).first()
    if user is None or user.pin_hash != _hash_pin(payload.pin):
        raise HTTPException(status_code=401, detail="Неверный табельный номер или PIN")
    token = create_token(user.tabno, user.role, user.camp)
    return LoginResponse(
        tabno=user.tabno, fio=user.fio, role=user.role, camp=user.camp, access_token=token,
    )
