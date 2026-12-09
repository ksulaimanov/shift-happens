"""Проверка правил расселения по всем проживаниям (GET /api/checks). Контракт — docs/api-new.md."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_role
from app.errors import ApiError
from app.models import User
from app.services.allocation_adapter import load_state_from_db
from app.services.invariants import stays_count, verify_invariants

router = APIRouter(prefix="/api", tags=["checks"])


@router.get("/checks")
def get_checks(
    camp: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
) -> dict:
    if current_user.camp is not None:
        if camp and camp != current_user.camp:
            raise ApiError(403, "FOREIGN_CAMP", "Нет доступа к данным другого лагеря")
        camp = current_user.camp
    state = load_state_from_db(db)
    return {
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "camp": camp,
        "stays_checked": stays_count(state, camp),
        "violations": verify_invariants(state, camp),
    }
