"""Заявки на обслуживание комнаты (регламент). Контракт — docs/api-new.md.

Полная реализация: переходы статусов (409 на недопустимых), запись каждой
смены статуса в RequestStatusEvent, создание WorkerNotification автору
заявки при каждой смене статуса. История переходов отдаётся в поле
"history" объекта заявки (дополнение к контракту, см. docs/api-new.md).
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_demo_today
from app.db import get_db
from app.dependencies import require_role
from app.errors import ApiError
from app.models import Bed, Building, RequestStatusEvent, RequestTicket, Room, Stay, User, WorkerNotification
from app.services.brigade import find_foremen_for_room
from app.services.events import publish
from app.services.repair import put_room_on_repair

router = APIRouter(prefix="/api", tags=["requests"])

CATEGORIES = {
    "plumbing": "Сантехника и горячая вода",
    "electricity": "Электричество",
    "heating": "Отопление",
    "door": "Дверь и замок",
    "furniture": "Мебель",
    "other": "Другое",
}

STATUSES = ("new", "in_progress", "done", "rejected")

STATUS_LABELS = {
    "new": "новая",
    "in_progress": "в работе",
    "done": "выполнена",
    "rejected": "отклонена",
}

# new -> in_progress/rejected; in_progress -> done/rejected; done/rejected — терминальные.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"in_progress", "rejected"},
    "in_progress": {"done", "rejected"},
    "done": set(),
    "rejected": set(),
}


class RequestCreate(BaseModel):
    category: str
    description: str
    urgency: str = "normal"
    # Только для роли foreman — заявка за сотрудника бригады; у worker игнорируется.
    for_tabno: str | None = None


class RequestPatch(BaseModel):
    status: str | None = None
    assignee: str | None = None
    commandant_comment: str | None = None


def _effective_camp(user: User, requested_camp: str | None) -> str | None:
    """См. app/routers/allocation.py — тот же трёхстрочный помощник."""
    if user.camp is not None:
        if requested_camp and requested_camp != user.camp:
            raise ApiError(403, "FOREIGN_CAMP", "Нет доступа к данным другого лагеря")
        return user.camp
    return requested_camp


def _active_stay(db: Session, tabno: str) -> tuple[Stay, str, str] | None:
    """(stay, camp, room_number) активного проживания сотрудника на сегодня демо-системы."""
    today = get_demo_today()
    row = (
        db.query(Stay, Building.camp, Room.room_number)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(
            Stay.tabno == tabno,
            Stay.kind == "Сотрудник",
            Stay.check_in <= today,
            Stay.check_out >= today,
        )
        .first()
    )
    return row if row else None


def _current_room(db: Session, tabno: str) -> tuple[str, str] | None:
    """(camp, room_number) текущего проживания — используется только самим
    вахтовиком при подаче заявки за себя."""
    row = _active_stay(db, tabno)
    return (row[1], row[2]) if row else None


def _serialize(db: Session, r: RequestTicket) -> dict:
    events = (
        db.query(RequestStatusEvent)
        .filter(RequestStatusEvent.request_id == r.id)
        .order_by(RequestStatusEvent.created_at.asc())
        .all()
    )
    fio_by_tabno = dict(db.query(User.tabno, User.fio).filter(User.tabno.in_({e.changed_by for e in events if e.changed_by})))
    history = [
        {
            "status": e.status,
            "comment": e.comment,
            "changed_by": e.changed_by,
            "changed_by_fio": fio_by_tabno.get(e.changed_by),
            "created_at": e.created_at,
        }
        for e in events
    ]
    return {
        "id": r.id,
        "camp": r.camp,
        "room": r.room,
        "author_tabno": r.author_tabno,
        "author_fio": r.author_fio,
        "category": r.category,
        "category_label": CATEGORIES.get(r.category, r.category),
        "description": r.description,
        "urgency": r.urgency,
        "status": r.status,
        "assignee": r.assignee,
        "commandant_comment": r.commandant_comment,
        "filed_by_tabno": r.filed_by_tabno,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "history": history,
    }


@router.post("/requests", status_code=201)
def create_request(
    body: RequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("worker", "foreman")),
) -> dict:
    if body.category not in CATEGORIES:
        raise ApiError(422, "BAD_CATEGORY", "Неизвестная категория заявки")
    if body.urgency not in ("normal", "urgent"):
        raise ApiError(422, "BAD_URGENCY", "Срочность должна быть «normal» или «urgent»")
    if not body.description.strip():
        raise ApiError(422, "EMPTY_DESCRIPTION", "Опишите, что нужно починить")

    filed_by_tabno: str | None = None
    if current_user.role == "foreman" and body.for_tabno:
        target = _active_stay(db, body.for_tabno)
        if target is None:
            raise ApiError(
                409, "NO_ACTIVE_STAY",
                "У сотрудника бригады нет активного проживания сегодня — заявку можно подать только из его комнаты",
            )
        stay, camp, room = target
        if stay.department != current_user.department or stay.shift != current_user.shift or camp != current_user.camp:
            raise ApiError(403, "FOREIGN_BRIGADE", "Сотрудник не входит в вашу бригаду")
        author_tabno, author_fio = stay.tabno, stay.fio
        filed_by_tabno = current_user.tabno
    else:
        # worker — всегда за себя; for_tabno для него игнорируется (допускается только для foreman).
        current_room = _current_room(db, current_user.tabno)
        if current_room is None:
            raise ApiError(
                409, "NO_ACTIVE_STAY",
                "У вас нет активного проживания сегодня — заявку можно подать только из своей комнаты",
            )
        camp, room = current_room
        author_tabno, author_fio = current_user.tabno, current_user.fio

    ticket = RequestTicket(
        camp=camp,
        room=room,
        author_tabno=author_tabno,
        author_fio=author_fio,
        category=body.category,
        description=body.description.strip(),
        urgency=body.urgency,
        status="new",
        filed_by_tabno=filed_by_tabno,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    publish("request_changed", ticket.camp, {"request_id": ticket.id, "status": ticket.status})
    return _serialize(db, ticket)


@router.get("/me/requests")
def my_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("worker")),
) -> list[dict]:
    rows = (
        db.query(RequestTicket)
        .filter(RequestTicket.author_tabno == current_user.tabno)
        .order_by(RequestTicket.created_at.desc())
        .all()
    )
    return [_serialize(db, r) for r in rows]


@router.get("/requests")
def list_requests(
    camp: str | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
) -> list[dict]:
    effective_camp = _effective_camp(current_user, camp)
    query = db.query(RequestTicket)
    if effective_camp:
        query = query.filter(RequestTicket.camp == effective_camp)
    if status:
        if status not in STATUSES:
            raise ApiError(422, "BAD_STATUS", "Неизвестный статус заявки")
        query = query.filter(RequestTicket.status == status)
    rows = query.order_by(RequestTicket.created_at.desc()).all()
    return [_serialize(db, r) for r in rows]


@router.patch("/requests/{request_id}")
def patch_request(
    request_id: int,
    body: RequestPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant")),
) -> dict:
    ticket = db.get(RequestTicket, request_id)
    if ticket is None:
        raise ApiError(404, "NOT_FOUND", "Заявка не найдена")
    if current_user.camp and ticket.camp != current_user.camp:
        raise ApiError(403, "FOREIGN_CAMP", "Заявка относится к другому лагерю")

    if body.assignee is not None:
        ticket.assignee = body.assignee
    if body.commandant_comment is not None:
        ticket.commandant_comment = body.commandant_comment

    if body.status is not None:
        if body.status not in STATUSES:
            raise ApiError(422, "BAD_STATUS", "Неизвестный статус заявки")
        if body.status not in ALLOWED_TRANSITIONS[ticket.status]:
            raise ApiError(
                409, "BAD_TRANSITION",
                f"Переход «{ticket.status} → {body.status}» недопустим",
            )
        ticket.status = body.status
        db.add(RequestStatusEvent(
            request_id=ticket.id,
            status=ticket.status,
            comment=ticket.commandant_comment,
            changed_by=current_user.tabno,
        ))
        db.add(WorkerNotification(
            tabno=ticket.author_tabno,
            kind="request_status_changed",
            text=f"Статус вашей заявки №{ticket.id} изменён: {STATUS_LABELS[ticket.status]}",
            payload=json.dumps({"request_id": ticket.id, "status": ticket.status}),
        ))
        for brigade_foreman in find_foremen_for_room(db, ticket.camp, ticket.room, get_demo_today()):
            db.add(WorkerNotification(
                tabno=brigade_foreman.tabno,
                kind="brigade_request_done",
                text=f"Заявка №{ticket.id} по комнате {ticket.room} изменила статус: {STATUS_LABELS[ticket.status]}",
                payload=json.dumps({"request_id": ticket.id, "status": ticket.status, "room": ticket.room}),
            ))

    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    publish("request_changed", ticket.camp, {"request_id": ticket.id, "status": ticket.status})
    return _serialize(db, ticket)


@router.post("/requests/{request_id}/room-repair")
def room_repair(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant")),
) -> dict:
    ticket = db.get(RequestTicket, request_id)
    if ticket is None:
        raise ApiError(404, "NOT_FOUND", "Заявка не найдена")
    if current_user.camp and ticket.camp != current_user.camp:
        raise ApiError(403, "FOREIGN_CAMP", "Заявка относится к другому лагерю")
    room = db.query(Room).filter(Room.room_number == ticket.room).first()
    if room is None:
        raise ApiError(404, "NOT_FOUND", "Комната заявки не найдена")
    if room.status == "на ремонте":
        raise ApiError(409, "ROOM_ALREADY_ON_REPAIR", "Комната уже на ремонте")

    result = put_room_on_repair(db, room, db.get(Building, room.building_id).camp, request_id=ticket.id)
    db.add(RequestStatusEvent(
        request_id=ticket.id, status=ticket.status, comment="Комната поставлена на ремонт", changed_by=current_user.tabno,
    ))
    db.commit()
    db.refresh(ticket)
    return {"request": _serialize(db, ticket), "room_number": room.room_number, "room_status": room.status, **result}
