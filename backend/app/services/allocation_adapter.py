"""Адаптер между хранилищем (SQLAlchemy/SQLite) и чистым allocation.py.

load_state_from_db собирает allocation.State из таблиц. save_allocation_result
переносит результат allocate() обратно в БД, переиспользуя
allocation.apply_assignments() для самой логики переноса (кому где жить) —
здесь только перевод её результата на язык строк БД (вставка/удаление
записей), без повторной реализации правил расселения.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from sqlalchemy import select
from sqlalchemy.orm import Session

import allocation as alloc
from app.models import AllocationRun, Bed, Building, Employee, Notification, PinnedHome, Room, Stay


def load_state_from_db(session: Session) -> alloc.State:
    buildings = {b.id: b for b in session.scalars(select(Building))}

    rooms: dict[str, alloc.Room] = {}
    room_by_id: dict[int, Room] = {}
    for room in session.scalars(select(Room)):
        room_by_id[room.id] = room
        building = buildings[room.building_id]
        rooms[room.room_number] = alloc.Room(
            room_id=room.room_number, corpus=building.code, camp=building.camp,
            floor=room.floor, capacity=room.capacity, female_floor=room.female_floor, status=room.status,
        )

    employees_by_id: dict[int, Employee] = {e.id: e for e in session.scalars(select(Employee))}
    tabno_by_employee_id = {e.id: e.tabno for e in employees_by_id.values()}

    beds: dict[str, alloc.Bed] = {}
    bed_code_by_id: dict[int, str] = {}
    for bed in session.scalars(select(Bed)):
        bed_code_by_id[bed.id] = bed.bed_code
        room = room_by_id[bed.room_id]
        building = buildings[room.building_id]
        beds[bed.bed_code] = alloc.Bed(
            bed_id=bed.bed_code, room_id=room.room_number, corpus=building.code, camp=building.camp,
            primary_tabno=tabno_by_employee_id.get(bed.primary_employee_id),
            partner_tabno=tabno_by_employee_id.get(bed.partner_employee_id),
        )

    employees: dict[str, alloc.Employee] = {}
    for emp in employees_by_id.values():
        partner = employees_by_id.get(emp.partner_employee_id) if emp.partner_employee_id else None
        employees[emp.tabno] = alloc.Employee(
            tabno=emp.tabno, fio=emp.fio, gender=emp.gender, department=emp.department,
            position=emp.position, category=emp.category, camp=emp.camp, shift=emp.shift,
            group=emp.wave_group, partner_tabno=partner.tabno if partner else None,
        )

    occupancy: dict[str, list[alloc.Stay]] = {}
    for stay in session.scalars(select(Stay)):
        bed_code = bed_code_by_id[stay.bed_id]
        home_bed_code = bed_code_by_id.get(stay.home_bed_id) if stay.home_bed_id else None
        occupancy.setdefault(bed_code, []).append(alloc.Stay(
            tabno=stay.tabno, fio=stay.fio, gender=stay.gender, department=stay.department,
            position=stay.position, shift=stay.shift, check_in=stay.check_in, check_out=stay.check_out,
            kind=stay.kind, assignment_type=stay.placement_type, temp_reason=stay.temp_reason,
            home_bed_id=home_bed_code, approval_status=stay.approval_status,
        ))

    pinned_homes = {
        pin.tabno: bed_code_by_id[pin.bed_id]
        for pin in session.scalars(select(PinnedHome))
        if pin.bed_id in bed_code_by_id
    }

    return alloc.State(rooms=rooms, beds=beds, employees=employees, occupancy=occupancy, pinned_homes=pinned_homes)


def save_allocation_result(
    session: Session,
    state: alloc.State,
    departures: list[alloc.Person],
    assignments: list[alloc.Assignment],
    notifications: list[alloc.Notification],
    wave_file: str | None = None,
    run_date=None,
) -> AllocationRun:
    """Применяет результат allocate() к переданному in-memory state (через
    allocation.apply_assignments — без дублирования правил) и зеркалит это
    изменение в БД: закрывает выехавших, вставляет новые stays/notifications,
    обновляет закреплённые временные койки новых сотрудников."""

    alloc.apply_assignments(state, departures, assignments)

    run = AllocationRun(wave_file=wave_file, run_date=run_date, status="черновик")
    session.add(run)
    session.flush()

    bed_rows = {b.bed_code: b for b in session.scalars(select(Bed))}

    # Выезд не стирает проживание, а заканчивает его накануне даты выезда: до этой даты
    # человек по-прежнему в лагере (заселённость на любую дату остаётся правдивой), а койка
    # свободна для заезжающего сменщика в день выезда.
    for person in departures:
        day_before = person.check_out - timedelta(days=1)
        for stay in session.query(Stay).filter(Stay.tabno == person.tabno, Stay.check_out >= person.check_out).all():
            if stay.check_in > day_before:
                session.delete(stay)
            else:
                stay.check_out = day_before

    for a in assignments:
        bed = bed_rows[a.bed_id]
        home_bed = bed_rows.get(a.home_bed_id) if a.home_bed_id else None
        session.add(Stay(
            bed_id=bed.id, tabno=a.tabno, fio=a.fio, gender=a.gender, department=a.department,
            position=a.position, shift=a.shift, kind="Сотрудник", check_in=a.check_in, check_out=a.check_out,
            placement_type=a.assignment_type, temp_reason=a.temp_reason, reason=a.reason,
            approval_status=a.approval_status,
            home_bed_id=home_bed.id if home_bed else None, allocation_run_id=run.id,
        ))
        if a.temp_reason == "new_employee":
            pin = session.get(PinnedHome, a.tabno)
            if pin:
                pin.bed_id = bed.id
            else:
                session.add(PinnedHome(tabno=a.tabno, bed_id=bed.id))

    for n in notifications:
        bed = bed_rows.get(n.bed_id) if n.bed_id else None
        session.add(Notification(
            role=n.role, tabno=n.tabno, fio=n.fio, code=n.code, message=n.message, camp=n.camp,
            bed_id=bed.id if bed else None, status="новое", allocation_run_id=run.id,
        ))

    session.commit()
    return run


def approve_stay(session: Session, stay_id: int, approved_by: str) -> Stay:
    """Комендант подтверждает размещение — permanent подтверждаются сразу
    внутри save_allocation_result, эта функция для temporary/needs_approval
    и переездов из execute_return (все они создаются с approval_status
    "pending_commandant")."""

    stay = session.get(Stay, stay_id)
    if stay is None:
        raise ValueError(f"запись о проживании {stay_id} не найдена")
    stay.approval_status = "approved"
    stay.approved_by = approved_by
    stay.approved_at = datetime.now(timezone.utc)
    session.commit()
    return stay


def reject_stay(session: Session, state: alloc.State, stay_id: int) -> tuple[Stay | None, alloc.Unplaced | None]:
    """Комендант отклонил предложенную койку: вызывает
    allocation.reassign_after_rejection (меняет state напрямую, без
    дублирования правил расселения) и зеркалит результат в БД — удаляет
    отклонённую запись, вставляет новое предложение, если оно нашлось."""

    db_stay = session.get(Stay, stay_id)
    if db_stay is None:
        raise ValueError(f"запись о проживании {stay_id} не найдена")

    bed_rows = {b.bed_code: b for b in session.scalars(select(Bed))}
    bed_code_by_id = {b.id: code for code, b in bed_rows.items()}
    bed_code = bed_code_by_id[db_stay.bed_id]
    tabno = db_stay.tabno

    session.delete(db_stay)
    session.flush()

    new_assignment, unplaced, notifications = alloc.reassign_after_rejection(state, bed_code, tabno)

    new_stay_row = None
    if new_assignment is not None:
        bed = bed_rows[new_assignment.bed_id]
        home_bed = bed_rows.get(new_assignment.home_bed_id) if new_assignment.home_bed_id else None
        new_stay_row = Stay(
            bed_id=bed.id, tabno=new_assignment.tabno, fio=new_assignment.fio, gender=new_assignment.gender,
            department=new_assignment.department, position=new_assignment.position, shift=new_assignment.shift,
            kind="Сотрудник", check_in=new_assignment.check_in, check_out=new_assignment.check_out,
            placement_type=new_assignment.assignment_type, temp_reason=new_assignment.temp_reason,
            reason=new_assignment.reason, approval_status=new_assignment.approval_status,
            home_bed_id=home_bed.id if home_bed else None,
        )
        session.add(new_stay_row)
        if new_assignment.temp_reason == "new_employee":
            pin = session.get(PinnedHome, new_assignment.tabno)
            if pin:
                pin.bed_id = bed.id
            else:
                session.add(PinnedHome(tabno=new_assignment.tabno, bed_id=bed.id))

    for n in notifications:
        bed = bed_rows.get(n.bed_id) if n.bed_id else None
        session.add(Notification(
            role=n.role, tabno=n.tabno, fio=n.fio, code=n.code, message=n.message, camp=n.camp,
            bed_id=bed.id if bed else None, status="новое",
        ))

    session.commit()
    return new_stay_row, unplaced
