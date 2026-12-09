"""Ремонт комнаты: перевод жильцов во временные места в П4 и возврат после ремонта.

Подбор мест целиком на функциях allocation.py (_find_corpus_bed,
_find_p4_female_room_bed, plan_returns, execute_return); здесь только перенос
результата в БД и уведомления вахтовикам. Проживание переводится на новую
койку на месте (та же запись Stay), поэтому в комнате на ремонте не остаётся
ничего, что нарушило бы правило REPAIR_ROOM.
"""

from __future__ import annotations

import dataclasses
import json

from sqlalchemy.orm import Session

import allocation as alloc
from app.config import get_demo_today
from app.models import Bed, Building, Notification, Room, Stay, WorkerNotification
from app.services.allocation_adapter import load_state_from_db
from app.services.events import publish
from app.services.reasons import unplaced_reason


def _person(stay: Stay, camp: str) -> alloc.Person:
    return alloc.Person(
        tabno=stay.tabno, fio=stay.fio, gender=stay.gender, department=stay.department, position=stay.position,
        shift=stay.shift, camp=camp, check_in=stay.check_in, check_out=stay.check_out,
    )


def _find_p4_bed(state: alloc.State, person: alloc.Person, category: str | None) -> alloc.Bed | None:
    if person.gender != "Ж":
        return alloc._find_corpus_bed(state, person, category, "П4")
    # женщине подходит только временно женская комната П4; _find_p4_female_room_bed
    # смену не проверяет, поэтому комнату со сменным конфликтом исключаем и ищем дальше
    excluded: frozenset[str] = frozenset()
    while (bed := alloc._find_p4_female_room_bed(state, person, excluded)) is not None:
        if not alloc._room_shift_conflict(state, bed.room_id, person.shift, person.check_in, person.check_out):
            return bed
        excluded |= {b.bed_id for b in state.beds_in_room(bed.room_id)}
    return None


def _notify(db: Session, tabno: str, kind: str, text: str, room_number: str, bed_code: str | None, stay_id: int | None) -> None:
    db.add(WorkerNotification(
        tabno=tabno, kind=kind, text=text,
        payload=json.dumps({"room_number": room_number, "bed_code": bed_code, "stay_id": stay_id}),
    ))


def put_room_on_repair(db: Session, room: Room, camp: str, request_id: int | None) -> dict:
    """Комната «на ремонте»; жильцов (check_out не раньше сегодняшней даты демо) — в П4."""
    today = get_demo_today()
    state = load_state_from_db(db)
    state.rooms[room.room_number] = dataclasses.replace(state.rooms[room.room_number], status="на ремонте")
    bed_rows = {b.bed_code: b for b in db.query(Bed).all()}
    bed_code_by_id = {b.id: code for code, b in bed_rows.items()}

    room_bed_codes = [b.bed_id for b in state.beds_in_room(room.room_number)]
    rows = (
        db.query(Stay)
        .filter(Stay.bed_id.in_([bed_rows[c].id for c in room_bed_codes]), Stay.check_out >= today)
        .order_by(Stay.check_in, Stay.tabno)
        .all()
    )
    for code in room_bed_codes:  # жильцы освобождают места в state, чтобы не мешать друг другу при подборе
        state.occupancy[code] = [s for s in state.stays_in(code) if s.check_out < today]

    moved, unplaced = [], []
    for stay in rows:
        home_code = bed_code_by_id[stay.bed_id]
        person = _person(stay, state.beds[home_code].camp)
        employee = state.employees.get(stay.tabno)
        bed = _find_p4_bed(state, person, employee.category if employee else None)
        is_staff = stay.kind == "Сотрудник"
        if bed is None:
            reason = f"комната {room.room_number} на ремонте, в резервном корпусе П4 свободных мест нет"
            unplaced.append({"tabno": stay.tabno, "fio": stay.fio, "code": "NO_BED_IN_CAMP", "reason": reason, **unplaced_reason(reason)})
            db.add(Notification(
                role="manager", tabno=stay.tabno, fio=stay.fio, code="NO_BED_IN_CAMP", message=reason, camp=camp, status="новое",
            ))
            if is_staff:
                _notify(db, stay.tabno, "room_repair",
                        f"Комната {room.room_number} поставлена на ремонт, место в П4 пока не найдено — обратитесь к коменданту",
                        room.room_number, None, None)
            db.delete(stay)
            continue
        state.occupancy.setdefault(bed.bed_id, []).append(alloc.Stay(
            tabno=stay.tabno, fio=stay.fio, gender=stay.gender, department=stay.department, position=stay.position,
            shift=stay.shift, check_in=stay.check_in, check_out=stay.check_out, kind=stay.kind,
            assignment_type="temporary", temp_reason="repair", home_bed_id=home_code, approval_status="pending_commandant",
        ))
        stay.bed_id = bed_rows[bed.bed_id].id
        stay.home_bed_id = bed_rows[home_code].id
        stay.placement_type, stay.temp_reason = "temporary", "repair"
        stay.reason = f"комната {room.room_number} на ремонте, временно в П4 до возвращения на {home_code}"
        stay.approval_status, stay.approved_by, stay.approved_at = "pending_commandant", None, None
        moved.append({"stay_id": stay.id, "tabno": stay.tabno, "fio": stay.fio, "bed_code": bed.bed_id})
        if is_staff:
            _notify(db, stay.tabno, "room_repair",
                    f"Комната {room.room_number} поставлена на ремонт: вас временно переселяют на койку {bed.bed_id} (ждёт подтверждения коменданта)",
                    room.room_number, bed.bed_id, stay.id)

    room.status = "на ремонте"
    room.repair_request_id = request_id
    publish("repair_started", camp, {"room_number": room.room_number, "repair_request_id": request_id})
    return {"moved": moved, "unplaced": unplaced}


def return_room(db: Session, room: Room) -> list[dict]:
    """Комната «работает»: вернувшимся жильцам предлагается койка в ней (pending_commandant)."""
    camp = db.get(Building, room.building_id).camp
    room.status, room.repair_request_id = "работает", None
    db.flush()
    state = load_state_from_db(db)
    bed_rows = {b.bed_code: b for b in db.query(Bed).all()}
    in_room = {b.bed_id for b in state.beds_in_room(room.room_number)}
    returns = []
    for plan in alloc.plan_returns(state):
        if plan.to_bed_id not in in_room:
            continue
        stay = next(s for s in state.stays_in(plan.from_bed_id) if s.tabno == plan.tabno)
        person = alloc.Person(
            tabno=stay.tabno, fio=stay.fio, gender=stay.gender, department=stay.department, position=stay.position,
            shift=stay.shift, camp=state.beds[plan.to_bed_id].camp, check_in=stay.check_in, check_out=stay.check_out,
        )
        if not alloc._bed_eligible(state, state.beds[plan.to_bed_id], state.rooms[room.room_number], person):
            continue  # вернуть нельзя (смена, пол) — человек остаётся во временном месте
        row = db.query(Stay).filter(
            Stay.tabno == plan.tabno, Stay.bed_id == bed_rows[plan.from_bed_id].id, Stay.temp_reason == "repair",
        ).first()
        a = alloc.execute_return(state, plan)
        row.bed_id = bed_rows[plan.to_bed_id].id
        row.placement_type, row.temp_reason, row.home_bed_id = a.assignment_type, None, None
        row.reason, row.approval_status, row.approved_by, row.approved_at = a.reason, "pending_commandant", None, None
        returns.append({"stay_id": row.id, "tabno": row.tabno, "fio": row.fio, "from_bed": plan.from_bed_id, "to_bed": plan.to_bed_id})
        if row.kind == "Сотрудник":
            _notify(db, row.tabno, "room_returned",
                    f"Комната {room.room_number} снова в работе: вам предложено вернуться на койку {plan.to_bed_id} (ждёт подтверждения коменданта)",
                    room.room_number, plan.to_bed_id, row.id)
    publish("repair_returned", camp, {"room_number": room.room_number})
    return returns
