"""Мастер смены (foreman): состав бригады, отметка явки, заявки по комнатам
бригады. Контракт — docs/api-new.md, раздел «Мастер (foreman) и живые
события». Бригада = Employee/Stay с тем же camp+department+shift, что у
текущего пользователя-мастера (эти поля заполнены только у роли foreman).
"""

from __future__ import annotations

from datetime import date as date_type
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_demo_today
from app.db import get_db
from app.dependencies import require_role
from app.errors import ApiError
from app.models import AllocationRun, Bed, Building, Employee, Notification, RequestTicket, Room, Stay, User
from app.routers.requests import _serialize as _serialize_request
from app.services.brigade import stay_camp
from app.services.events import publish

router = APIRouter(prefix="/api/foreman", tags=["foreman"])

# Те же коды, что app/routers/allocation.py:_UNPLACED_CODES — человеку вообще
# не досталось койки (а не просто временное размещение ждёт подтверждения).
_UNPLACED_CODES = ("NO_BED_IN_CAMP", "female_floor_full")


def _bed_room_building(db: Session, *filters):
    return (
        db.query(Stay, Bed.bed_code, Room.room_number, Building.code)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(*filters)
        .all()
    )


def _brigade_filters(current_user: User, *extra):
    return (
        Stay.kind == "Сотрудник",
        Stay.department == current_user.department,
        Stay.shift == current_user.shift,
        Building.camp == current_user.camp,
        *extra,
    )


@router.get("/brigade")
def get_brigade(
    date: date_type | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("foreman")),
) -> dict:
    d = date or get_demo_today()
    end = d + timedelta(days=6)

    on_site_rows = _bed_room_building(
        db, *_brigade_filters(current_user, Stay.check_in <= d, Stay.check_out >= d)
    )
    on_site = [
        {
            "tabno": s.tabno,
            "fio": s.fio,
            "position": s.position,
            "corpus": corpus,
            "room_number": room_number,
            "bed_code": bed_code,
            "check_out": s.check_out,
            "arrival_status": s.arrival_status,
        }
        for s, bed_code, room_number, corpus in on_site_rows
    ]

    arriving_stay_rows = _bed_room_building(
        db, *_brigade_filters(current_user, Stay.check_in >= d, Stay.check_in <= end)
    )
    arriving: list[dict] = []
    for s, bed_code, room_number, corpus in arriving_stay_rows:
        status = "placed" if s.approval_status == "approved" else "pending"
        arriving.append({
            "tabno": s.tabno,
            "fio": s.fio,
            "check_in": s.check_in,
            "status": status,
            "reason": s.reason,
            "corpus": corpus,
            "room_number": room_number,
            "bed_code": bed_code,
            "stay_id": s.id,
            "arrival_status": s.arrival_status,
        })

    # unplaced: Notification того же лагеря с unplaced-кодом, у которой таб. №
    # резолвится в employees.csv с тем же department+shift, что у бригады —
    # у Notification самой нет department/shift (см. docs/api-new.md,
    # «Известное ограничение»: совсем новых сотрудников так не найти).
    notif_rows = (
        db.query(Notification, AllocationRun)
        .outerjoin(AllocationRun, Notification.allocation_run_id == AllocationRun.id)
        .filter(Notification.camp == current_user.camp, Notification.code.in_(_UNPLACED_CODES))
        .all()
    )
    tabnos = [n.tabno for n, _ in notif_rows]
    employees_by_tabno = (
        {e.tabno: e for e in db.query(Employee).filter(Employee.tabno.in_(tabnos)).all()} if tabnos else {}
    )
    for n, run in notif_rows:
        emp = employees_by_tabno.get(n.tabno)
        if emp is None or emp.department != current_user.department or emp.shift != current_user.shift:
            continue  # не в бригаде или не нашли сотрудника — молча пропускаем (осознанное ограничение)
        arriving.append({
            "tabno": n.tabno,
            "fio": n.fio,
            "check_in": run.run_date if run else None,
            "status": "unplaced",
            "reason": n.message,
            "corpus": None,
            "room_number": None,
            "bed_code": None,
            "stay_id": None,
            "arrival_status": None,
        })

    departing_rows = _bed_room_building(
        db, *_brigade_filters(current_user, Stay.check_out >= d, Stay.check_out <= end)
    )
    departing = [
        {
            "tabno": s.tabno,
            "fio": s.fio,
            "check_out": s.check_out,
            "corpus": corpus,
            "room_number": room_number,
            "bed_code": bed_code,
        }
        for s, bed_code, room_number, corpus in departing_rows
    ]

    not_arrived_ids = {s.id for s, *_ in on_site_rows if s.arrival_status == "not_arrived"}
    not_arrived_ids |= {s.id for s, *_ in arriving_stay_rows if s.arrival_status == "not_arrived"}

    counters = {
        "on_site": len(on_site),
        "arriving": len(arriving),
        "pending": sum(1 for a in arriving if a["status"] == "pending"),
        "unplaced": sum(1 for a in arriving if a["status"] == "unplaced"),
        "not_arrived": len(not_arrived_ids),
    }

    return {"date": d, "on_site": on_site, "arriving": arriving, "departing": departing, "counters": counters}


class ArrivalMark(BaseModel):
    status: str
    comment: str | None = None


@router.post("/arrivals/{stay_id}")
def mark_arrival(
    stay_id: int,
    body: ArrivalMark,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("foreman")),
) -> dict:
    stay = db.get(Stay, stay_id)
    if stay is None:
        raise ApiError(404, "NOT_FOUND", "Проживание не найдено")
    if body.status not in ("arrived", "not_arrived"):
        raise ApiError(422, "BAD_STATUS", "Статус явки может быть «arrived» или «not_arrived»")

    camp = stay_camp(db, stay.bed_id)
    if stay.department != current_user.department or stay.shift != current_user.shift or camp != current_user.camp:
        raise ApiError(403, "FOREIGN_BRIGADE", "Сотрудник не входит в вашу бригаду")

    today = get_demo_today()
    if today < stay.check_in:
        raise ApiError(409, "TOO_EARLY", "Отметить явку можно не раньше дня заезда")

    stay.arrival_status = body.status
    db.add(stay)

    if body.status == "not_arrived":
        comment_suffix = f" Комментарий мастера: {body.comment}" if body.comment else ""
        db.add(Notification(
            role="commandant",
            tabno=stay.tabno,
            fio=stay.fio,
            code="BRIGADE_NOT_ARRIVED",
            message=(
                f"Мастер смены {current_user.fio} отметил: сотрудник бригады {stay.fio} ({stay.tabno}) "
                f"не прибыл на вахту.{comment_suffix}"
            ),
            camp=camp,
            stay_id=stay.id,
            status="новое",
        ))

    db.commit()
    publish("arrival_marked", camp, {"stay_id": stay.id, "tabno": stay.tabno, "arrival_status": stay.arrival_status})
    return {"stay_id": stay.id, "arrival_status": stay.arrival_status}


@router.get("/requests")
def foreman_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("foreman")),
) -> list[dict]:
    today = get_demo_today()
    rows = _bed_room_building(db, *_brigade_filters(current_user, Stay.check_in <= today, Stay.check_out >= today))
    room_numbers = {room_number for _, _, room_number, _ in rows}
    if not room_numbers:
        return []
    tickets = (
        db.query(RequestTicket)
        .filter(RequestTicket.camp == current_user.camp, RequestTicket.room.in_(room_numbers))
        .order_by(RequestTicket.created_at.desc())
        .all()
    )
    return [_serialize_request(db, t) for t in tickets]
