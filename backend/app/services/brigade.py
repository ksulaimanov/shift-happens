"""Бригада мастера смены (foreman) — общие запросы, нужные в нескольких
роутерах (foreman.py, approvals.py, requests.py, allocation.py): лагерь
койки, поиск мастера по camp+department+shift, поиск мастеров, у которых
сегодня кто-то живёт в данной комнате. Контракт — docs/api-new.md.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.models import Bed, Building, Room, Stay, User


def stay_camp(db: Session, bed_id: int | None) -> str | None:
    """Лагерь койки через Bed -> Room -> Building (та же логика, что
    app/routers/approvals.py:_stay_camp — продублирована, чтобы сервис не
    зависел от роутера)."""
    if bed_id is None:
        return None
    row = (
        db.query(Building.camp)
        .join(Room, Room.building_id == Building.id)
        .join(Bed, Bed.room_id == Room.id)
        .filter(Bed.id == bed_id)
        .first()
    )
    return row[0] if row else None


def find_foreman(db: Session, camp: str | None, department: str | None, shift: str | None) -> User | None:
    """Мастер бригады camp+department+shift. Может не быть — не для каждой
    комбинации подразделение+смена завели пользователя-мастера; в этом
    случае уведомление просто не создаётся (не ошибка)."""
    if not camp or not department or not shift:
        return None
    return (
        db.query(User)
        .filter(User.role == "foreman", User.camp == camp, User.department == department, User.shift == shift)
        .first()
    )


def find_foremen_for_room(db: Session, camp: str, room_number: str, today: date) -> list[User]:
    """Мастера бригад, у которых сегодня в этой комнате живёт хоть один
    человек — комната может быть общей для нескольких подразделений/смен,
    поэтому возвращается список (без повторов по таб. № мастера)."""
    pairs = (
        db.query(Stay.department, Stay.shift)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(
            Stay.kind == "Сотрудник",
            Building.camp == camp,
            Room.room_number == room_number,
            Stay.check_in <= today,
            Stay.check_out >= today,
        )
        .distinct()
        .all()
    )
    foremen: list[User] = []
    seen_tabnos: set[str] = set()
    for department, shift in pairs:
        foreman = find_foreman(db, camp, department, shift)
        if foreman is not None and foreman.tabno not in seen_tabnos:
            seen_tabnos.add(foreman.tabno)
            foremen.append(foreman)
    return foremen
