"""Отчёт по заселённости корпусов на "сегодня" демо-системы
(app.config.get_demo_today()).

Решение по комнатам "на ремонте" (см. ТЗ, п.4): их вместимость НЕ входит в
"всего" коек корпуса — это были бы фантомные места, которые всё равно
никому не предложат (allocation._bed_eligible исключает такие комнаты).
Вместо этого для каждого корпуса считаются отдельные счётчики
under_repair_rooms/under_repair_beds, чтобы коменданту было видно, сколько
мест временно выведено из обращения, а не только "как будто их нет".
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date as date_type

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_demo_today
from app.db import get_db
from app.dependencies import require_role
from app.models import Bed, Building, Room, Stay, User

router = APIRouter(prefix="/api", tags=["occupancy"])


def _effective_camp(user: User, requested_camp: str | None) -> str | None:
    """См. app/routers/allocation.py — тот же трёхстрочный помощник."""
    if user.camp is not None:
        if requested_camp and requested_camp != user.camp:
            raise HTTPException(status_code=403, detail="Нет доступа к данным другого лагеря")
        return user.camp
    return requested_camp


@router.get("/occupancy")
def get_occupancy(
    camp: str | None = None,
    date: date_type | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
):
    effective_camp = _effective_camp(current_user, camp)
    today = date or get_demo_today()  # заселённость на дату: по умолчанию «сегодня» демо-системы

    buildings_query = db.query(Building)
    if effective_camp:
        buildings_query = buildings_query.filter(Building.camp == effective_camp)
    buildings = buildings_query.order_by(Building.code).all()
    if not buildings:
        return {"date": today, "buildings": [], "rooms": []}

    building_ids = [b.id for b in buildings]
    rooms = db.query(Room).filter(Room.building_id.in_(building_ids)).order_by(Room.room_number).all()
    rooms_by_building: dict[int, list[Room]] = defaultdict(list)
    for room in rooms:
        rooms_by_building[room.building_id].append(room)

    room_ids = [r.id for r in rooms]
    beds = db.query(Bed).filter(Bed.room_id.in_(room_ids)).all() if room_ids else []
    beds_by_room: dict[int, list[Bed]] = defaultdict(list)
    for bed in beds:
        beds_by_room[bed.room_id].append(bed)

    bed_ids = [b.id for b in beds]
    active_stays = (
        db.query(Stay)
        .filter(Stay.bed_id.in_(bed_ids), Stay.check_in <= today, Stay.check_out >= today)
        .all()
        if bed_ids else []
    )
    stays_by_bed: dict[int, list[Stay]] = defaultdict(list)
    for stay in active_stays:
        stays_by_bed[stay.bed_id].append(stay)

    buildings_out = []
    rooms_out = []
    for building in buildings:
        total_beds = 0
        occupied = 0
        pending = 0
        under_repair_rooms = 0
        under_repair_beds = 0

        for room in rooms_by_building.get(building.id, []):
            room_beds = beds_by_room.get(room.id, [])
            is_usable = room.status == "работает"
            if is_usable:
                total_beds += len(room_beds)
            else:
                under_repair_rooms += 1
                under_repair_beds += len(room_beds)

            residents = []
            for bed in room_beds:
                for stay in stays_by_bed.get(bed.id, []):
                    residents.append({
                        "bed_code": bed.bed_code,
                        "tabno": stay.tabno,
                        "fio": stay.fio,
                        "shift": stay.shift,
                        "check_in": stay.check_in,
                        "check_out": stay.check_out,
                        "approval_status": stay.approval_status,
                        "arrival_status": stay.arrival_status,
                    })
                    if is_usable:
                        if stay.approval_status == "pending_commandant":
                            pending += 1
                        else:
                            occupied += 1

            rooms_out.append({
                "room_number": room.room_number,
                "corpus": building.code,
                "floor": room.floor,
                "capacity": room.capacity,
                "status": room.status,
                "female_floor": room.female_floor,
                "repair_request_id": room.repair_request_id,
                "residents": residents,
            })

        buildings_out.append({
            "corpus": building.code,
            "camp": building.camp,
            "total_beds": total_beds,
            "occupied": occupied,
            "pending": pending,
            "free": total_beds - occupied - pending,
            "under_repair_rooms": under_repair_rooms,
            "under_repair_beds": under_repair_beds,
        })

    return {"date": today, "buildings": buildings_out, "rooms": rooms_out}
