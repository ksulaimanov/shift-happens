"""Ремонт комнаты по заявке и без неё (POST /api/requests/{id}/room-repair,
PATCH /api/rooms/{room}/status): жильцы переезжают в П4, проверка правил чистая."""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

import pytest

from app.config import get_demo_today
from app.models import Bed, Building, Room, Stay

CAMP_2700 = "Лагерь 2700"


def _checks(api, headers):
    body = api.get("/api/checks", headers=headers).json()
    assert body["violations"] == [], body["violations"]


def _patch(api, headers, room, status):
    return api.patch(f"/api/rooms/{quote(room)}/status", headers=headers, json={"status": status})


def _room_stays(db, room_number):
    today = get_demo_today()
    return (db.query(Stay).join(Bed, Stay.bed_id == Bed.id).join(Room, Bed.room_id == Room.id)
            .filter(Room.room_number == room_number, Stay.check_out >= today).all())


@pytest.fixture()
def short_1002(db):
    """В данных кейса все 50 коек П4 заняты гостями 14-20.12, а 1002 живёт до 20.12 — целиком в П4 его не поселить.
    Укорачиваем проживание 1002 до 13.12, чтобы проверить путь «переселён в П4»."""
    db.query(Stay).filter(Stay.tabno == "1002").update({"check_out": date(2026, 12, 13)})
    db.commit()


def _urgent_request(api, h):
    resp = api.post("/api/requests", headers=h["w1002"], json={"category": "plumbing", "description": "Прорвало трубу", "urgency": "urgent"})
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_urgent_request_room_repair_scenario_1002(api, h, db, short_1002):
    request_id = _urgent_request(api, h)
    resp = api.post(f"/api/requests/{request_id}/room-repair", headers=h["c1"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["room_number"] == "П1-201" and body["room_status"] == "на ремонте" and body["unplaced"] == []
    (moved,) = [m for m in body["moved"] if m["tabno"] == "1002"]
    assert moved["bed_code"].startswith("П4-")
    assert body["request"]["status"] == "new"
    assert body["request"]["history"][-1]["comment"] == "Комната поставлена на ремонт"
    assert body["request"]["history"][-1]["status"] == "new" and body["request"]["history"][-1]["changed_by"] == "9001"

    # размещение временное, ждёт коменданта, причина с кодом repair_p4
    pending = [a for a in api.get("/api/approvals", headers=h["c1"]).json() if a["stay_id"] == moved["stay_id"]]
    assert pending[0]["temp_reason"] == "repair" and pending[0]["reason_code"] == "repair_p4"
    assert pending[0]["home_bed"]["bed_code"] == "П1-201-1"

    # уведомление вахтовику
    (note,) = [n for n in api.get("/api/me/notifications", headers=h["w1002"]).json() if n["kind"] == "room_repair"]
    assert note["reason_code"] == "room_repair"
    assert note["reason_params"] == {"room_number": "П1-201", "bed_code": moved["bed_code"]}

    # шахматка знает про ремонт и заявку
    rooms = {r["room_number"]: r for r in api.get("/api/occupancy", headers=h["c1"]).json()["rooms"]}
    assert rooms["П1-201"]["status"] == "на ремонте" and rooms["П1-201"]["repair_request_id"] == request_id
    assert rooms["П1-201"]["residents"] == [] and rooms["П1-101"]["repair_request_id"] is None

    _checks(api, h["mgr"])  # ожидающие тоже проверяются
    assert api.post(f"/api/approvals/{moved['stay_id']}/approve", headers=h["c1"]).status_code == 200
    _checks(api, h["mgr"])

    # повторный вызов
    again = api.post(f"/api/requests/{request_id}/room-repair", headers=h["c1"])
    assert again.status_code == 409 and again.json()["code"] == "ROOM_ALREADY_ON_REPAIR"


def test_room_repair_errors(api, h):
    request_id = _urgent_request(api, h)
    assert api.post(f"/api/requests/{request_id}/room-repair", headers=h["c2"]).json()["code"] == "FOREIGN_CAMP"
    assert api.post(f"/api/requests/{request_id}/room-repair", headers=h["c2"]).status_code == 403
    assert api.post("/api/requests/9999/room-repair", headers=h["c1"]).json()["code"] == "NOT_FOUND"
    assert api.post(f"/api/requests/{request_id}/room-repair", headers=h["w1002"]).status_code == 403
    assert _patch(api, h["c2"], "П1-201", "на ремонте").json()["code"] == "FOREIGN_CAMP"
    assert _patch(api, h["c1"], "П9-999", "на ремонте").json()["code"] == "NOT_FOUND"
    bad = _patch(api, h["c1"], "П1-201", "сломана")
    assert bad.status_code == 422 and bad.json()["code"] == "BAD_STATUS"
    assert _patch(api, h["c1"], "П1-201", "на ремонте").status_code == 200
    assert _patch(api, h["c1"], "П1-201", "на ремонте").json()["code"] == "ROOM_ALREADY_ON_REPAIR"


def test_repair_without_request_and_return(api, h, db, short_1002):
    resp = _patch(api, h["c1"], "П1-201", "на ремонте")
    assert resp.status_code == 200 and resp.json()["returns"] == []
    moved = resp.json()["moved"]
    assert any(m["tabno"] == "1002" for m in moved)
    assert api.get("/api/occupancy", headers=h["c1"]).json()["rooms"][0]["repair_request_id"] is None
    _checks(api, h["c1"])

    back = _patch(api, h["c1"], "П1-201", "работает")
    assert back.status_code == 200
    body = back.json()
    assert body["room_status"] == "работает" and body["moved"] == [] and body["unplaced"] == []
    ret = next(r for r in body["returns"] if r["tabno"] == "1002")
    assert ret["to_bed"] == "П1-201-1" and ret["from_bed"].startswith("П4-")

    kinds = [n["kind"] for n in api.get("/api/me/notifications", headers=h["w1002"]).json()]
    assert "room_returned" in kinds and "room_repair" in kinds
    note = next(n for n in api.get("/api/me/notifications", headers=h["w1002"]).json() if n["kind"] == "room_returned")
    assert note["reason_params"] == {"room_number": "П1-201", "bed_code": "П1-201-1"}
    pending = api.get("/api/approvals", headers=h["c1"]).json()
    assert next(a for a in pending if a["stay_id"] == ret["stay_id"])["reason_code"] == "return_home"
    _checks(api, h["c1"])
    assert api.get("/api/checks", headers=h["c1"]).json()["stays_checked"] == api.get("/api/checks", headers=h["mgr"], params={"camp": "Пионерский лагерь"}).json()["stays_checked"]


def test_repair_in_camp_2700_has_no_p4_so_all_unplaced(api, h, db):
    room = next(r for (r,) in db.query(Room.room_number).join(Building, Room.building_id == Building.id).filter(Building.camp == CAMP_2700)
                if _room_stays(db, r))
    people = {s.tabno for s in _room_stays(db, room)}
    resp = _patch(api, h["c2"], room, "на ремонте")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["moved"] == [] and {u["tabno"] for u in body["unplaced"]} == people
    assert all(u["code"] == "NO_BED_IN_CAMP" and u["reason_code"] == "repair_no_p4" for u in body["unplaced"])
    _checks(api, h["c2"])
    assert _patch(api, h["c1"], room, "на ремонте").json()["code"] == "FOREIGN_CAMP"


def test_many_rooms_on_repair_keep_rules_clean(api, h, db):
    """Ремонт десятка комнат подряд из разных корпусов (в том числе женского этажа П3) и возврат — правила не нарушены."""
    rooms = []
    for corpus in ("П1", "П2", "П3", "П2", "П3", "П1", "П2", "П3", "П2", "П1", "П3", "П2"):
        pick = next((r for (r,) in db.query(Room.room_number).join(Building, Room.building_id == Building.id)
                     .filter(Building.code == corpus, Room.status == "работает").order_by(Room.room_number)
                     if r not in rooms and _room_stays(db, r)), None)
        if pick:
            rooms.append(pick)
    assert len(rooms) >= 8
    for room in rooms:
        assert _patch(api, h["c1"], room, "на ремонте").status_code == 200
        _checks(api, h["c1"])
    for room in rooms:
        assert _patch(api, h["c1"], room, "работает").status_code == 200
        _checks(api, h["c1"])


def test_repair_when_p4_is_full_goes_to_unplaced(api, h, db):
    """Исходные данные: 1002 живёт до 20.12, а П4 занят гостями 14-20.12 — честный unplaced, а не падение."""
    request_id = _urgent_request(api, h)
    body = api.post(f"/api/requests/{request_id}/room-repair", headers=h["c1"]).json()
    (u,) = [u for u in body["unplaced"] if u["tabno"] == "1002"]
    assert u["code"] == "NO_BED_IN_CAMP" and u["reason_code"] == "repair_no_p4" and all(m["tabno"] != "1002" for m in body["moved"])
    (note,) = [n for n in api.get("/api/me/notifications", headers=h["w1002"]).json() if n["kind"] == "room_repair"]
    assert note["reason_params"] == {"room_number": "П1-201", "bed_code": None}
    assert _room_stays(db, "П1-201") == []
    _checks(api, h["c1"])


def test_women_from_repaired_female_floor_go_to_temporarily_female_p4_room(api, h, db):
    room = next(r for (r,) in db.query(Room.room_number).join(Building, Room.building_id == Building.id)
                .filter(Building.code == "П3", Room.female_floor.is_(True)).order_by(Room.room_number)
                if any(s.kind == "Сотрудник" for s in _room_stays(db, r)))
    for s in _room_stays(db, room):
        s.check_out = date(2026, 12, 13)  # до начала гостевой брони П4
    db.commit()
    body = _patch(api, h["c1"], room, "на ремонте").json()
    assert body["moved"] and all(m["bed_code"].startswith("П4-") for m in body["moved"])
    _checks(api, h["c1"])
    assert all(r["to_bed"].startswith(room) for r in _patch(api, h["c1"], room, "работает").json()["returns"])
    _checks(api, h["c1"])
