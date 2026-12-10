"""Проверка правил расселения (app/services/invariants.py, GET /api/checks):
на реальных данных нарушений нет, а на искусственно испорченном состоянии
каждое из пяти правил ловится отдельно."""

from __future__ import annotations

from datetime import date

import pytest

import allocation as alloc
from app.services.allocation_adapter import load_state_from_db
from app.services.invariants import verify_invariants
from seed import DATA_DIR

WAVES = sorted((DATA_DIR / "Списки_на_вахту_Excel").glob("Вахта_*.xlsx"))
DEMO = DATA_DIR.parent / "demo" / "Вахта_демо.xlsx"


def _upload(api, headers, path):
    resp = api.post("/api/shifts/upload", headers=headers, files={"file": (path.name, path.read_bytes(), "application/octet-stream")})
    assert resp.status_code == 200, resp.text


def _checks(api, headers, **params):
    resp = api.get("/api/checks", headers=headers, params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_clean_seed_has_no_violations(api, h):
    body = _checks(api, h["mgr"])
    assert body["violations"] == [] and body["stays_checked"] > 0 and body["camp"] is None
    assert body["checked_at"].endswith("Z")


def test_all_waves_have_no_violations(api, h):
    for path in WAVES:
        _upload(api, h["c1"], path)
        assert _checks(api, h["mgr"])["violations"] == [], path.name


def test_demo_after_all_waves_has_no_violations(api, h):
    for path in [*WAVES, DEMO]:
        _upload(api, h["c1"], path)
    assert _checks(api, h["mgr"])["violations"] == []


def test_demo_on_clean_seed_has_no_violations(api, h):
    _upload(api, h["c1"], DEMO)
    assert _checks(api, h["mgr"])["violations"] == []


def test_checks_camp_access(api, h):
    assert api.get("/api/checks", headers=h["c1"], params={"camp": "Лагерь 2700"}).json() == {
        "code": "FOREIGN_CAMP", "message": "Нет доступа к данным другого лагеря"}
    assert api.get("/api/checks", headers=h["c1"], params={"camp": "Лагерь 2700"}).status_code == 403
    assert _checks(api, h["c1"])["camp"] == "Пионерский лагерь"
    assert _checks(api, h["mgr"], camp="Лагерь 2700")["camp"] == "Лагерь 2700"
    assert api.get("/api/checks", headers=h["w1002"]).status_code == 403


# --- испорченное состояние ---------------------------------------------------

D1, D2 = date(2026, 12, 12), date(2026, 12, 20)


def _stay(tabno, gender="М", shift="Дневная", kind="Сотрудник", check_in=D1, check_out=D2):
    return alloc.Stay(tabno=tabno, fio=f"Тест {tabno}", gender=gender, department="ЗИФ", position="Аппаратчик",
                      shift=shift, check_in=check_in, check_out=check_out, kind=kind)


@pytest.fixture()
def state(db):
    state = load_state_from_db(db)
    assert verify_invariants(state) == []
    return state


def _free_room(state, corpus, female=False, camp="Пионерский лагерь"):
    """Первая комната корпуса с двумя и более койками, очищенная от проживаний."""
    for room in state.rooms.values():
        beds = state.beds_in_room(room.room_id)
        if (room.corpus == corpus and room.camp == camp and room.female_floor == female and room.is_usable
                and len(beds) >= 2):
            for b in beds:
                state.occupancy[b.bed_id] = []
            return room, sorted(b.bed_id for b in beds)[:2]
    raise AssertionError("нет пустой комнаты")


def _codes(state):
    return sorted({v["code"] for v in verify_invariants(state)})


def test_catches_bed_overlap(state):
    _, (bed, _) = _free_room(state, "П2")
    state.occupancy[bed] = [_stay("t1"), _stay("t2", check_in=date(2026, 12, 15), check_out=date(2026, 12, 25))]
    (v,) = verify_invariants(state)
    assert v["code"] == "BED_OVERLAP" and v["bed_code"] == bed and {p["tabno"] for p in v["people"]} == {"t1", "t2"}
    state.occupancy[bed][1] = _stay("t2", check_in=date(2026, 12, 21), check_out=date(2026, 12, 30))  # без пересечения
    assert verify_invariants(state) == []


def test_catches_shift_mix(state):
    room, (b1, b2) = _free_room(state, "П2")
    state.occupancy[b1] = [_stay("t1", shift="Дневная")]
    state.occupancy[b2] = [_stay("t2", shift="Ночная")]
    (v,) = verify_invariants(state)
    assert v["code"] == "SHIFT_MIX" and v["bed_code"] is None and v["room_number"] == room.room_id
    # гость без смены и сменщик в другие даты — не нарушение
    state.occupancy[b2] = [_stay("g1", shift=None, kind="Гость"), _stay("t3", shift="Ночная", check_in=date(2027, 1, 1), check_out=date(2027, 1, 9))]
    assert verify_invariants(state) == []


def test_catches_gender_floor(state):
    _, (male_bed, _) = _free_room(state, "П3", female=True)
    _, (female_bed, _) = _free_room(state, "П2")
    state.occupancy[male_bed] = [_stay("m1", gender="М")]
    state.occupancy[female_bed] = [_stay("f1", gender="Ж")]
    assert _codes(state) == ["GENDER_FLOOR"]
    assert {v["people"][0]["tabno"] for v in verify_invariants(state)} == {"m1", "f1"}


def test_gender_temporary_female_room_in_p4(state):
    _, (b1, b2) = _free_room(state, "П4")
    state.occupancy[b1] = [_stay("f1", gender="Ж")]
    assert verify_invariants(state) == []  # временно женская комната П4
    state.occupancy[b2] = [_stay("m1", gender="М")]
    assert _codes(state) == ["GENDER_FLOOR"]  # мужчина в комнате, где на эти даты живёт женщина
    state.occupancy[b2] = [_stay("m2", gender="М", check_in=date(2027, 1, 1), check_out=date(2027, 1, 9))]
    assert verify_invariants(state) == []  # даты не пересекаются


def test_gender_floor_normalizes_non_canonical_stored_gender(state):
    """Нестрогая запись пола в уже сохранённом проживании ("ж" строчными,
    латинская "m") не должна маскировать нарушение правила женского этажа —
    /api/checks сравнивает нормализованный пол, не трогая allocate()."""
    _, (male_bed, _) = _free_room(state, "П3", female=True)
    state.occupancy[male_bed] = [_stay("m1", gender="m")]  # латинская m, строчная
    assert _codes(state) == ["GENDER_FLOOR"]

    _, (female_bed, _) = _free_room(state, "П2")
    state.occupancy[female_bed] = [_stay("f1", gender=" ж ")]  # пробелы, строчная
    assert _codes(state) == ["GENDER_FLOOR"]


def test_catches_repair_room(state):
    room, (bed, _) = _free_room(state, "П2")
    state.rooms[room.room_id] = alloc.Room(**{**room.__dict__, "status": "на ремонте"})
    state.occupancy[bed] = [_stay("t1")]
    (v,) = verify_invariants(state)
    assert v["code"] == "REPAIR_ROOM" and v["bed_code"] == bed
    state.occupancy[bed] = [_stay("t1", check_in=date(2026, 11, 1), check_out=date(2026, 12, 9))]  # уже выехал до DEMO_TODAY
    assert verify_invariants(state) == []


def test_catches_foreign_camp(state):
    emp = next(e for e in state.employees.values() if e.camp == "Лагерь 2700")
    _, (bed, _) = _free_room(state, "П2")
    state.occupancy[bed] = [_stay(emp.tabno, gender=emp.gender, shift=emp.shift)]
    (v,) = verify_invariants(state)
    assert v["code"] == "FOREIGN_CAMP" and v["camp"] == "Пионерский лагерь"
    state.occupancy[bed] = [_stay("новичок-вне-справочника")]
    assert verify_invariants(state) == []  # людей не из справочника пропускаем
