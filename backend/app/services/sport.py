"""Бизнес-логика спорта: /api/me (должность + текущее расселение),
разворачивание недельного шаблона SportSession в конкретные календарные
даты, бронирование занятий с проверкой вместимости, учёт посещаемости.

SportSession хранит НЕДЕЛЬНЫЙ шаблон (weekday без привязки к дате) —
конкретное занятие определяется парой (session_id, booking_date).

Про блокировку в create_booking: приложение однопроцессное, БД — один
файл SQLite. Для защиты от гонки "осталось 1 место, пришло 20 запросов
одновременно" этого достаточно: module-level threading.Lock() вокруг
проверки вместимости + вставки Booking серилизует создание записей в
рамках процесса. Распределённая блокировка (БД advisory lock, Redis и
т. п.) здесь излишня — сознательное упрощение для демо-масштаба.
"""

from __future__ import annotations

import threading
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Bed, Booking, Building, Employee, Room, SportFacility, SportSession, Stay, User

WEEKDAY_ORDER = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]  # date.weekday(): Пн=0 ... Вс=6

_booking_lock = threading.Lock()


def weekday_label(d: date) -> str:
    return WEEKDAY_ORDER[d.weekday()]


def find_employee_by_tabno(db: Session, tabno: str) -> Employee | None:
    return db.query(Employee).filter(Employee.tabno == tabno).first()


def active_booking_count(db: Session, session_id: int, booking_date: date) -> int:
    return (
        db.query(Booking)
        .filter(
            Booking.session_id == session_id,
            Booking.booking_date == booking_date,
            Booking.status != "отменён",
        )
        .count()
    )


# ---------------------------------------------------------------------------
# GET /api/me
# ---------------------------------------------------------------------------

def get_me_info(db: Session, user: User, today: date) -> dict:
    info: dict = {
        "tabno": user.tabno,
        "fio": user.fio,
        "role": user.role,
        "camp": user.camp,
        "department": None,
        "position": None,
        "shift": None,
        "wave_group": None,
        "stay": None,
    }

    employee = find_employee_by_tabno(db, user.tabno)
    if employee is None:
        return info

    info["department"] = employee.department
    info["position"] = employee.position
    info["shift"] = employee.shift
    info["wave_group"] = employee.wave_group

    stay = (
        db.query(Stay)
        .filter(
            Stay.tabno == user.tabno,
            Stay.kind == "Сотрудник",
            Stay.check_in <= today,
            Stay.check_out >= today,
        )
        .first()
    )
    if stay is None:
        return info

    bed_room_building = (
        db.query(Bed, Room, Building)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(Bed.id == stay.bed_id)
        .first()
    )
    if bed_room_building is None:
        return info

    bed, room, building = bed_room_building
    info["stay"] = {
        "room_number": room.room_number,
        "bed_code": bed.bed_code,
        "corpus": building.code,
        "camp": building.camp,
        "check_in": stay.check_in,
        "check_out": stay.check_out,
    }
    return info


# ---------------------------------------------------------------------------
# GET /api/sport/schedule
# ---------------------------------------------------------------------------

def weekly_schedule(db: Session, camp: str, start_date: date, days: int = 7) -> list[dict]:
    sessions = (
        db.query(SportSession)
        .join(SportFacility)
        .filter(SportFacility.camp == camp)
        .all()
    )

    result = []
    for offset in range(days):
        d = start_date + timedelta(days=offset)
        label = weekday_label(d)
        for s in sessions:
            if s.weekday != label:
                continue
            booked = active_booking_count(db, s.id, d)
            result.append(
                {
                    "date": d,
                    "weekday": label,
                    "start_time": s.start_time,
                    "end_time": s.end_time,
                    "facility_name": s.facility.name,
                    "session_type": s.session_type,
                    "capacity": s.facility.capacity_per_session,
                    "booked": booked,
                    "free": s.facility.capacity_per_session - booked,
                    "session_id": s.id,
                }
            )
    result.sort(key=lambda r: (r["date"], r["start_time"]))
    return result


# ---------------------------------------------------------------------------
# POST/DELETE /api/sport/bookings, GET /api/me/bookings
# ---------------------------------------------------------------------------

def create_booking(db: Session, user: User, session_id: int, booking_date: date) -> Booking:
    employee = find_employee_by_tabno(db, user.tabno)
    if employee is None:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    session_obj = db.query(SportSession).filter(SportSession.id == session_id).first()
    if session_obj is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")

    facility = session_obj.facility
    if facility.camp != user.camp:
        raise HTTPException(status_code=403, detail="Занятие проводится в другом лагере")

    if session_obj.weekday != weekday_label(booking_date):
        raise HTTPException(status_code=400, detail="Дата не соответствует дню недели этого занятия")

    with _booking_lock:
        duplicate = (
            db.query(Booking)
            .filter(
                Booking.session_id == session_id,
                Booking.booking_date == booking_date,
                Booking.employee_id == employee.id,
                Booking.status != "отменён",
            )
            .first()
        )
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="Вы уже записаны на это занятие")

        booked = active_booking_count(db, session_id, booking_date)
        if booked >= facility.capacity_per_session:
            raise HTTPException(status_code=409, detail="Нет свободных мест на это занятие")

        booking = Booking(session_id=session_id, employee_id=employee.id, booking_date=booking_date)
        db.add(booking)
        db.commit()
        db.refresh(booking)

    return booking


def cancel_booking(db: Session, user: User, booking_id: int) -> Booking:
    employee = find_employee_by_tabno(db, user.tabno)
    if employee is None:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if booking is None or booking.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Запись не найдена")

    # Помечаем "отменён", а не удаляем строку — так остаётся история для
    # посещаемости/отчётов инструктора.
    #
    # Решение по WorkerNotification (docs/api-new.md, kind "booking_cancelled"):
    # этот эндпоинт (DELETE /api/sport/bookings/{id}) разрешает вахтовику
    # отменить только свою собственную запись — выше `booking.employee_id
    # != employee.id` уже отсекает чужие. Уведомление "вы отменили своё
    # занятие" не несёт человеку новой информации (он сам только что нажал
    # кнопку отмены), поэтому здесь оно НЕ создаётся. kind остаётся
    # зарезервированным в контракте на случай, если появится отмена не
    # самим вахтовиком (инструктор отменяет занятие при реорганизации) —
    # тогда уведомление нужно будет создавать в точке этого другого вызова.
    booking.status = "отменён"
    db.commit()
    db.refresh(booking)
    return booking


def list_my_bookings(db: Session, user: User) -> list[dict]:
    employee = find_employee_by_tabno(db, user.tabno)
    if employee is None:
        return []

    bookings = (
        db.query(Booking)
        .filter(Booking.employee_id == employee.id)
        .order_by(Booking.booking_date)
        .all()
    )
    result = []
    for b in bookings:
        s = b.session
        result.append(
            {
                "id": b.id,
                "session_id": b.session_id,
                "facility_name": s.facility.name,
                "date": b.booking_date,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "status": b.status,
                "attended": b.attended,
            }
        )
    return result


# ---------------------------------------------------------------------------
# Инструктор: GET /api/sport/sessions, roster, attendance
# ---------------------------------------------------------------------------

def sessions_for_instructor(db: Session, camp: str, d: date) -> list[dict]:
    label = weekday_label(d)
    sessions = (
        db.query(SportSession)
        .join(SportFacility)
        .filter(SportFacility.camp == camp, SportSession.weekday == label)
        .all()
    )
    result = []
    for s in sessions:
        booked = active_booking_count(db, s.id, d)
        result.append(
            {
                "session_id": s.id,
                "facility_name": s.facility.name,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "session_type": s.session_type,
                "capacity": s.facility.capacity_per_session,
                "booked": booked,
            }
        )
    result.sort(key=lambda r: r["start_time"])
    return result


def roster_for_session(db: Session, session_id: int, camp: str, d: date) -> list[dict]:
    session_obj = db.query(SportSession).filter(SportSession.id == session_id).first()
    if session_obj is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    if session_obj.facility.camp != camp:
        raise HTTPException(status_code=403, detail="Занятие в другом лагере")

    rows = (
        db.query(Booking, Employee)
        .join(Employee, Booking.employee_id == Employee.id)
        .filter(
            Booking.session_id == session_id,
            Booking.booking_date == d,
            Booking.status != "отменён",
        )
        .all()
    )
    return [
        {"booking_id": b.id, "tabno": e.tabno, "fio": e.fio, "attended": b.attended}
        for b, e in rows
    ]


def set_attendance(db: Session, session_id: int, camp: str, booking_date: date, tabno: str, attended: bool) -> Booking:
    session_obj = db.query(SportSession).filter(SportSession.id == session_id).first()
    if session_obj is None:
        raise HTTPException(status_code=404, detail="Занятие не найдено")
    if session_obj.facility.camp != camp:
        raise HTTPException(status_code=403, detail="Занятие в другом лагере")

    employee = find_employee_by_tabno(db, tabno)
    if employee is None:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    booking = (
        db.query(Booking)
        .filter(
            Booking.session_id == session_id,
            Booking.booking_date == booking_date,
            Booking.employee_id == employee.id,
            Booking.status != "отменён",
        )
        .first()
    )
    if booking is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")

    booking.attended = attended
    db.commit()
    db.refresh(booking)
    return booking
