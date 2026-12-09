"""Уведомления вахтовику (и мастеру смены — WorkerNotification адресуется
любому таб. №, не только роли worker). Контракт — docs/api-new.md.

Создание уведомлений (подтверждение/отклонение размещения комендантом, смена
статуса заявки, отмена записи на занятие, уведомления мастеру о бригаде) —
хуками в approvals.py/requests.py/routers/allocation.py/sport-сервисе.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_role
from app.errors import ApiError
from app.models import User, WorkerNotification
from app.services.reasons import worker_notification

router = APIRouter(prefix="/api/me/notifications", tags=["notifications"])


def _serialize(n: WorkerNotification) -> dict:
    return {
        "id": n.id,
        "kind": n.kind,
        "text": n.text,
        "payload": n.payload,
        "is_read": n.is_read,
        "created_at": n.created_at,
        **worker_notification(n.kind, n.payload),
    }


@router.get("")
def list_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("worker", "foreman")),
) -> list[dict]:
    rows = (
        db.query(WorkerNotification)
        .filter(WorkerNotification.tabno == current_user.tabno)
        .order_by(WorkerNotification.created_at.desc())
        .all()
    )
    return [_serialize(n) for n in rows]


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("worker", "foreman")),
) -> dict:
    count = (
        db.query(WorkerNotification)
        .filter(WorkerNotification.tabno == current_user.tabno, WorkerNotification.is_read.is_(False))
        .count()
    )
    return {"unread_count": count}


@router.post("/{notification_id}/read")
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("worker", "foreman")),
) -> dict:
    n = db.get(WorkerNotification, notification_id)
    if n is None or n.tabno != current_user.tabno:
        raise ApiError(404, "NOT_FOUND", "Уведомление не найдено")
    n.is_read = True
    db.add(n)
    db.commit()
    return {"id": n.id, "is_read": n.is_read}
