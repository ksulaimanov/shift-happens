"""Загрузка исходных CSV (data/source) в SQLite.

Переиспользует загрузчики allocation.py (build_initial_state,
load_guest_bookings) вместо повторного разбора комнат/коек/сотрудников —
правила парсинга CSV и упаковки гостей в П4 живут только в одном месте.

Повторный запуск не дублирует данные: каждый блок сидирования сначала
проверяет, не заполнена ли уже соответствующая таблица.

Запуск: python backend/seed.py
"""

from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy.orm import Session

import allocation as alloc
from app.db import Base, SessionLocal, engine
from app.models import (
    AllocationRun,
    Bed,
    Building,
    Employee,
    Guest,
    PinnedHome,
    Room,
    SportFacility,
    SportSession,
    Stay,
    User,
)

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "source"

CAMP_PIONEER = "Пионерский лагерь"
CAMP_2700 = "Лагерь 2700"

# (таб. №, PIN, роль, ФИО, лагерь) — вход в систему по таб. № + PIN.
# Один сервер на оба лагеря: у worker/commandant/instructor есть camp (запросы
# фильтруются по нему), у manager camp=None — видит оба лагеря.
TEST_USERS = [
    ("1001", "1234", "worker", "Бакиев Кубан", CAMP_PIONEER),
    # на 10.12 живёт в П1-201-1 (заезд 05.12) — для показа экрана «Моя вахта» с комнатой
    ("1002", "1235", "worker", "Орозбеков Жаныбек", CAMP_PIONEER),
    ("9001", "2345", "commandant", "Нурланов Эрлан (комендант Пионерского лагеря)", CAMP_PIONEER),
    ("9005", "2346", "commandant", "Жумабекова Айгуль (комендант Лагеря 2700)", CAMP_2700),
    ("9002", "3456", "foreman", "Сыдыкова Жаркын (мастер смены)", CAMP_PIONEER),
    ("9003", "4567", "instructor", "Осмонов Медер (инструктор, Пионерский лагерь)", CAMP_PIONEER),
    ("9006", "4568", "instructor", "Исаев Нурлан (инструктор, Лагерь 2700)", CAMP_2700),
    ("9004", "5678", "manager", "Асанов Бакыт (руководитель, оба лагеря)", None),
]


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _hash_pin(pin: str) -> str:
    return hashlib.sha256(pin.encode()).hexdigest()


def _seed_buildings(session: Session, state: alloc.State) -> dict[str, Building]:
    existing = {b.code: b for b in session.query(Building).all()}
    if existing:
        return existing
    camp_by_corpus = {room.corpus: room.camp for room in state.rooms.values()}
    result = {}
    for code, camp in sorted(camp_by_corpus.items()):
        building = Building(code=code, camp=camp)
        session.add(building)
        result[code] = building
    session.flush()
    return result


def _seed_rooms(session: Session, state: alloc.State, buildings: dict[str, Building]) -> dict[str, Room]:
    existing = {r.room_number: r for r in session.query(Room).all()}
    if existing:
        return existing
    result = {}
    for room_id, room in state.rooms.items():
        db_room = Room(
            room_number=room_id, building_id=buildings[room.corpus].id,
            floor=room.floor, capacity=room.capacity, female_floor=room.female_floor, status=room.status,
        )
        session.add(db_room)
        result[room_id] = db_room
    session.flush()
    return result


def _seed_employees(session: Session, state: alloc.State) -> dict[str, Employee]:
    existing = {e.tabno: e for e in session.query(Employee).all()}
    if existing:
        return existing
    result = {}
    for tabno, emp in state.employees.items():
        db_emp = Employee(
            tabno=emp.tabno, fio=emp.fio, gender=emp.gender, department=emp.department,
            position=emp.position, category=emp.category, camp=emp.camp, shift=emp.shift,
            wave_group=emp.group,
        )
        session.add(db_emp)
        result[tabno] = db_emp
    session.flush()
    for tabno, emp in state.employees.items():
        if emp.partner_tabno and emp.partner_tabno in result:
            result[tabno].partner_employee_id = result[emp.partner_tabno].id
    session.flush()
    return result


def _seed_beds(session: Session, state: alloc.State, rooms: dict[str, Room],
                employees: dict[str, Employee]) -> dict[str, Bed]:
    existing = {b.bed_code: b for b in session.query(Bed).all()}
    if existing:
        return existing
    result = {}
    for bed_id, bed in state.beds.items():
        db_bed = Bed(
            bed_code=bed_id, room_id=rooms[bed.room_id].id,
            primary_employee_id=employees[bed.primary_tabno].id if bed.primary_tabno in employees else None,
            partner_employee_id=employees[bed.partner_tabno].id if bed.partner_tabno in employees else None,
        )
        session.add(db_bed)
        result[bed_id] = db_bed
    session.flush()
    return result


def _seed_guests(session: Session, bookings: list[alloc.GuestBooking]) -> dict[str, Guest]:
    existing = {g.guest_code: g for g in session.query(Guest).all()}
    if existing:
        return existing
    result = {}
    for booking in bookings:
        db_guest = Guest(
            guest_code=booking.guest_id, fio=booking.fio, gender=booking.gender,
            organization=booking.organization, purpose=booking.purpose,
            check_in=booking.check_in, check_out=booking.check_out,
        )
        session.add(db_guest)
        result[booking.guest_id] = db_guest
    session.flush()
    return result


def _seed_initial_stays(session: Session, state: alloc.State, beds: dict[str, Bed],
                         employees: dict[str, Employee], guests: dict[str, Guest]) -> None:
    if session.query(Stay).count() > 0:
        return
    seed_run = AllocationRun(wave_file=None, run_date=None, status="подтверждён")
    session.add(seed_run)
    session.flush()
    for bed_id, stays in state.occupancy.items():
        for stay in stays:
            emp = employees.get(stay.tabno)
            guest = guests.get(stay.tabno)
            session.add(Stay(
                bed_id=beds[bed_id].id, tabno=stay.tabno, fio=stay.fio, gender=stay.gender,
                department=stay.department, position=stay.position, shift=stay.shift,
                kind=stay.kind, check_in=stay.check_in, check_out=stay.check_out,
                placement_type=stay.assignment_type, temp_reason=stay.temp_reason,
                approval_status=stay.approval_status,
                employee_id=emp.id if emp else None, guest_id=guest.id if guest else None,
                allocation_run_id=seed_run.id,
            ))
    session.flush()


def _seed_sport(session: Session, data_dir: Path) -> None:
    if session.query(SportFacility).count() > 0:
        return
    facility_by_key = {}
    for row in _read_csv(data_dir / "спорт_объекты.csv"):
        facility = SportFacility(
            name=row["Объект"], camp=row["Лагерь"],
            capacity_per_session=int(row["Мест на одно занятие"]), instructor=row["Инструктор"],
        )
        session.add(facility)
        facility_by_key[(row["Объект"], row["Лагерь"])] = facility
    session.flush()
    for row in _read_csv(data_dir / "спорт_расписание.csv"):
        facility = facility_by_key[(row["Объект"], row["Лагерь"])]
        session.add(SportSession(
            facility_id=facility.id, weekday=row["День"], start_time=row["Начало"],
            end_time=row["Конец"], session_type=row["Тип"],
        ))
    session.flush()


def _seed_users(session: Session) -> None:
    if session.query(User).count() > 0:
        return
    for tabno, pin, role, fio, camp in TEST_USERS:
        session.add(User(tabno=tabno, pin_hash=_hash_pin(pin), role=role, fio=fio, camp=camp))
    session.flush()


def seed_database(session: Session, data_dir: Path = DATA_DIR) -> None:
    state = alloc.build_initial_state(data_dir)
    guest_bookings = alloc.load_guest_bookings(data_dir / "гости_брони.csv")

    buildings = _seed_buildings(session, state)
    rooms = _seed_rooms(session, state, buildings)
    employees = _seed_employees(session, state)
    beds = _seed_beds(session, state, rooms, employees)
    guests = _seed_guests(session, guest_bookings)
    _seed_initial_stays(session, state, beds, employees, guests)
    _seed_sport(session, data_dir)
    _seed_users(session)
    session.commit()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
    print("Готово: справочники, комнаты, койки, сотрудники, брони гостей, спорт, пользователи загружены.")


if __name__ == "__main__":
    main()
