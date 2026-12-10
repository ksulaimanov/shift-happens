"""Проверка правил расселения по готовому состоянию (allocation.State).

Не зависит от allocate(): правила записаны заново и проверяют результат —
все проживания, включая ожидающие подтверждения коменданта. Нарушения
отдаются в форме контракта docs/api-new.md (GET /api/checks).
"""

from __future__ import annotations

from datetime import date

import allocation as alloc
from app.config import get_demo_today


def _norm_gender(value: str | None) -> str | None:
    """Защитная нормализация для сравнения: в базе теоретически может
    остаться проживание со старой/нестрогой записью пола (например, из
    данных, загруженных до валидации в allocation._parse_wave_sheet).
    Используется только для сравнения здесь, в БД ничего не переписывает."""
    if not value:
        return value
    normalized = str(value).strip().upper().replace("M", "М")
    return normalized if normalized in ("М", "Ж") else value


def _person(stay: alloc.Stay) -> dict:
    return {
        "tabno": stay.tabno, "fio": stay.fio, "shift": stay.shift,
        "check_in": stay.check_in.isoformat(), "check_out": stay.check_out.isoformat(),
    }


def _violation(code: str, state: alloc.State, bed_id: str | None, room_id: str, stays: list[alloc.Stay]) -> dict:
    room = state.rooms[room_id]
    return {
        "code": code, "bed_code": bed_id, "room_number": room_id, "corpus": room.corpus,
        "camp": room.camp, "people": [_person(s) for s in stays],
    }


def _overlapping(stays: list[alloc.Stay], differs=lambda a, b: True) -> list[alloc.Stay]:
    """Проживания, у которых есть хотя бы одно пересечение по датам с другим (differs — доп. условие пары)."""
    out = []
    for i, a in enumerate(stays):
        if any(i != j and a.overlaps(b.check_in, b.check_out) and differs(a, b) for j, b in enumerate(stays)):
            out.append(a)
    return out


def stays_count(state: alloc.State, camp: str | None = None) -> int:
    return sum(
        len(stays) for bed_id, stays in state.occupancy.items()
        if camp is None or state.beds[bed_id].camp == camp
    )


def verify_invariants(state: alloc.State, camp: str | None = None, today: date | None = None) -> list[dict]:
    today = today or get_demo_today()
    violations: list[dict] = []
    by_room: dict[str, list[tuple[str, alloc.Stay]]] = {}
    for bed_id, stays in state.occupancy.items():
        bed = state.beds[bed_id]
        for s in stays:
            by_room.setdefault(bed.room_id, []).append((bed_id, s))

    for bed_id, stays in sorted(state.occupancy.items()):
        room_id = state.beds[bed_id].room_id
        room = state.rooms[room_id]

        clash = _overlapping(stays)
        if clash:
            violations.append(_violation("BED_OVERLAP", state, bed_id, room_id, clash))

        if not room.is_usable:
            active = [s for s in stays if s.check_out >= today]  # прошедшие проживания не считаются
            if active:
                violations.append(_violation("REPAIR_ROOM", state, bed_id, room_id, active))

        for s in stays:
            employee = state.employees.get(s.tabno)
            if s.kind == "Сотрудник" and employee and employee.camp != room.camp:
                violations.append(_violation("FOREIGN_CAMP", state, bed_id, room_id, [s]))

    for room_id, entries in sorted(by_room.items()):
        room = state.rooms[room_id]
        staff = [s for _, s in entries if s.kind == "Сотрудник" and s.shift]
        mixed = _overlapping(staff, lambda a, b: a.shift != b.shift)
        if mixed:
            violations.append(_violation("SHIFT_MIX", state, None, room_id, mixed))

        for bed_id, s in entries:
            gender = _norm_gender(s.gender)
            if gender is None:
                continue
            if room.female_floor:
                bad = gender != "Ж"
            elif gender == "Ж":
                # женщина вне женского этажа допустима только во временно женской комнате П4
                bad = room.corpus != "П4" or any(
                    _norm_gender(o.gender) == "М" and o.overlaps(s.check_in, s.check_out) for _, o in entries
                )
            else:
                # мужчина во временно женской комнате П4 (там на эти даты живёт женщина)
                bad = room.corpus == "П4" and any(
                    _norm_gender(o.gender) == "Ж" and o.overlaps(s.check_in, s.check_out) for _, o in entries
                )
            if bad:
                violations.append(_violation("GENDER_FLOOR", state, bed_id, room_id, [s]))

    if camp:
        violations = [v for v in violations if v["camp"] == camp]
    return violations
