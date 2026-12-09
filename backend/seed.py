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
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

import allocation as alloc
from app.config import get_demo_today
from app.db import Base, SessionLocal, engine
from app.models import (
    AllocationRun,
    Bed,
    Building,
    Employee,
    Guest,
    PinnedHome,
    RequestStatusEvent,
    RequestTicket,
    Room,
    SportFacility,
    SportSession,
    Stay,
    User,
    WorkerNotification,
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
    # заезжает 21.12 по демо-файлу: временное размещение в П4 ждёт подтверждения, уведомление приходит ему
    ("1233", "1236", "worker", "Райымбеков Эрмек", CAMP_PIONEER),
    # живёт в П1-201-2 до 12.12 (сосед 1002): при ремонте комнаты получает место в П4 до начала гостевых броней 14.12
    ("1004", "1237", "worker", "Үсөнов Медер", CAMP_PIONEER),
    ("9001", "2345", "commandant", "Нурланов Эрлан (комендант Пионерского лагеря)", CAMP_PIONEER),
    ("9005", "2346", "commandant", "Жумабекова Айгуль (комендант Лагеря 2700)", CAMP_2700),
    # ЗИФ/Дневная — подразделение с наибольшим числом людей в Пионерском лагере
    # в дневную смену (92 из data/source/сотрудники.csv) — бригада мастера.
    ("9002", "3456", "foreman", "Сыдыкова Жаркын (мастер смены, ЗИФ)", CAMP_PIONEER, "ЗИФ", "Дневная"),
    ("9003", "4567", "instructor", "Осмонов Медер (инструктор, Пионерский лагерь)", CAMP_PIONEER),
    ("9006", "4568", "instructor", "Исаев Нурлан (инструктор, Лагерь 2700)", CAMP_2700),
    ("9004", "5678", "manager", "Асанов Бакыт (руководитель, оба лагеря)", None),
]

# Демо-заявки на обслуживание (requests) — минимум по одной на статус
# new/in_progress/done/rejected, в обоих лагерях, от сотрудников с активным
# проживанием на DEMO_TODAY (комната/лагерь подставляются из их Stay, см.
# _seed_requests). tabno 1002 — тестовый вахтовик с логином (worker), у
# остальных логина нет, но это реальные сотрудники из заселение_*.csv с
# активной комнатой — заявка от них смотрится логично на демо.
DEMO_REQUESTS = [
    {
        "tabno": "1002", "category": "plumbing", "urgency": "urgent",
        "description": "Течёт кран, вода капает всю ночь",
        "status": "new", "assignee": None, "commandant_comment": None,
        "changed_by": None, "days_ago": 0,
    },
    {
        "tabno": "1012", "category": "electricity", "urgency": "normal",
        "description": "Не работает розетка у кровати",
        "status": "in_progress", "assignee": "Электрик Талант",
        "commandant_comment": "Придём после обеда", "changed_by": "9001", "days_ago": 1,
    },
    {
        "tabno": "1018", "category": "door", "urgency": "normal",
        "description": "Заедает замок входной двери",
        "status": "done", "assignee": "Слесарь Нурлан",
        "commandant_comment": "Заменили замок", "changed_by": "9001", "days_ago": 3,
    },
    {
        "tabno": "1006", "category": "furniture", "urgency": "normal",
        "description": "Сломана ножка кровати",
        "status": "rejected", "assignee": None,
        "commandant_comment": "Кровать на балансе соседнего крыла, заявку передали туда",
        "changed_by": "9001", "days_ago": 2,
    },
    {
        "tabno": "1574", "category": "heating", "urgency": "urgent",
        "description": "Не греют батареи, в комнате холодно",
        "status": "in_progress", "assignee": "Монтажник Бекзат",
        "commandant_comment": "Проверяем стояк", "changed_by": "9005", "days_ago": 1,
    },
]

REQUEST_STATUS_LABELS = {
    "new": "новая",
    "in_progress": "в работе",
    "done": "выполнена",
    "rejected": "отклонена",
}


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
    for row in TEST_USERS:
        tabno, pin, role, fio, camp = row[:5]
        department, shift = (row[5], row[6]) if len(row) > 5 else (None, None)
        session.add(User(
            tabno=tabno, pin_hash=_hash_pin(pin), role=role, fio=fio, camp=camp,
            department=department, shift=shift,
        ))
    session.flush()


def _seed_requests(session: Session) -> None:
    """Демо-заявки на обслуживание (requests) в обоих лагерях, в разных
    статусах — см. DEMO_REQUESTS. Комната/лагерь берутся из Stay автора на
    DEMO_TODAY (как в app/routers/requests.py:_current_room), поэтому
    запись пропускается, если у автора на деле нет активного проживания —
    заявка без комнаты не смотрелась бы логично на демо. Для заявок не в
    статусе "new" сразу проставляем историю (RequestStatusEvent) и
    уведомление (WorkerNotification) — как если бы комендант их уже
    обработал через PATCH /api/requests/{id}."""
    if session.query(RequestTicket).count() > 0:
        return

    today = get_demo_today()

    def _room_and_camp(tabno: str) -> tuple[str, str] | None:
        row = (
            session.query(Room.room_number, Building.camp)
            .select_from(Stay)
            .join(Bed, Stay.bed_id == Bed.id)
            .join(Room, Bed.room_id == Room.id)
            .join(Building, Room.building_id == Building.id)
            .filter(
                Stay.tabno == tabno, Stay.kind == "Сотрудник",
                Stay.check_in <= today, Stay.check_out >= today,
            )
            .first()
        )
        return (row[0], row[1]) if row else None

    employees_by_tabno = {e.tabno: e for e in session.query(Employee).all()}

    for item in DEMO_REQUESTS:
        tabno = item["tabno"]
        employee = employees_by_tabno.get(tabno)
        room_camp = _room_and_camp(tabno)
        if employee is None or room_camp is None:
            continue
        room, camp = room_camp

        created_at = datetime.now(timezone.utc) - timedelta(days=item["days_ago"], hours=2)
        ticket = RequestTicket(
            camp=camp, room=room, author_tabno=tabno, author_fio=employee.fio,
            category=item["category"], description=item["description"], urgency=item["urgency"],
            status="new", created_at=created_at, updated_at=created_at,
        )
        session.add(ticket)
        session.flush()

        if item["status"] != "new":
            changed_at = created_at + timedelta(hours=3)
            ticket.assignee = item["assignee"]
            ticket.commandant_comment = item["commandant_comment"]
            ticket.status = item["status"]
            ticket.updated_at = changed_at
            session.add(RequestStatusEvent(
                request_id=ticket.id, status=item["status"], comment=item["commandant_comment"],
                changed_by=item["changed_by"], created_at=changed_at,
            ))
            session.add(WorkerNotification(
                tabno=tabno, kind="request_status_changed",
                text=f"Статус вашей заявки №{ticket.id} изменён: {REQUEST_STATUS_LABELS.get(item['status'], item['status'])}",
                payload=json.dumps({"request_id": ticket.id, "status": item["status"]}),
                created_at=changed_at,
            ))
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
    _seed_requests(session)
    session.commit()


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed_database(session)
    print("Готово: справочники, комнаты, койки, сотрудники, брони гостей, спорт, пользователи загружены.")


if __name__ == "__main__":
    main()
