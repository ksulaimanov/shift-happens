"""Сброс демо-БД из интерфейса (та же логика, что scripts/reset_demo.py),
чтобы комендант/руководитель могли подготовиться к повторному показу без
терминала. Контракт — docs/api-new.md."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from fastapi import APIRouter, Depends

from app.db import Base, SessionLocal, engine
from app.dependencies import require_role
from app.models import User
from app.services.events import publish

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/reset")
def reset_demo(
    current_user: User = Depends(require_role("commandant", "manager")),
) -> dict:
    import seed  # модуль backend/seed.py, не пакет app — тот же загрузчик, что у скрипта

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed.seed_database(session)
    publish("demo_reset", None, {})
    return {"status": "ok", "message": "Демо-данные сброшены к исходному состоянию"}
