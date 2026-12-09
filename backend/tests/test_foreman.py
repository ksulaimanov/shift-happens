"""HTTP-тесты мастера смены (`/api/foreman/*`, `for_tabno` в `/api/requests`,
уведомления мастеру) и шины живых событий (`app.services.events`). Контракт —
docs/api-new.md, раздел «Мастер (foreman) и живые события».

Переиспользует общие фикстуры tests/conftest.py (api/db/h) — полное
приложение на изолированной БД с демо-сидом. Мастер 9002 — бригада
«ЗИФ»/«Дневная» в Пионерском лагере (см. seed.py TEST_USERS).

SSE-эндпоинт (`GET /api/events`) тестируется напрямую через
app.services.events, а не через HTTP: TestClient не умеет удобно держать
бесконечный text/event-stream (см. docs/api-new.md про это же ограничение).
"""

from __future__ import annotations

from datetime import timedelta

from app.config import get_demo_today
from app.models import Bed, Building, Notification, RequestTicket, Room, Stay, WorkerNotification
from app.services import events as events_service

CAMP_PIONEER = "Пионерский лагерь"
BRIGADE_DEPARTMENT = "ЗИФ"
BRIGADE_SHIFT = "Дневная"


def _brigade_on_site_query(db):
    today = get_demo_today()
    return (
        db.query(Stay)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(
            Stay.kind == "Сотрудник",
            Stay.department == BRIGADE_DEPARTMENT,
            Stay.shift == BRIGADE_SHIFT,
            Building.camp == CAMP_PIONEER,
            Stay.check_in <= today,
            Stay.check_out >= today,
        )
    )


def _first_brigade_stay(db) -> Stay:
    stay = _brigade_on_site_query(db).order_by(Stay.id).first()
    assert stay is not None, "ожидался хотя бы один сотрудник бригады ЗИФ/Дневная на сегодня"
    return stay


def _foreign_brigade_stay(db) -> Stay:
    today = get_demo_today()
    stay = (
        db.query(Stay)
        .filter(Stay.kind == "Сотрудник", Stay.check_in <= today, Stay.check_out >= today)
        .filter((Stay.department != BRIGADE_DEPARTMENT) | (Stay.shift != BRIGADE_SHIFT))
        .first()
    )
    assert stay is not None, "ожидался сотрудник не из бригады мастера"
    return stay


def _free_bed_id(db, camp: str = CAMP_PIONEER) -> int:
    used = {s.bed_id for s in db.query(Stay).all()}
    rows = (
        db.query(Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(Building.camp == camp)
        .all()
    )
    for (bed_id,) in rows:
        if bed_id not in used:
            return bed_id
    raise AssertionError("не нашлось свободной койки для теста")


# ---------------------------------------------------------------------------
# GET /api/foreman/brigade
# ---------------------------------------------------------------------------


def test_brigade_requires_foreman_role(api, h):
    resp = api.get("/api/foreman/brigade", headers=h["c1"])
    assert resp.status_code == 403


def test_brigade_on_site_matches_department_shift_and_camp(api, h, db):
    resp = api.get("/api/foreman/brigade", headers=h["f1"])
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["date"] == get_demo_today().isoformat()
    assert body["on_site"], "ожидались сотрудники бригады ЗИФ/Дневная"
    assert body["counters"]["on_site"] == len(body["on_site"]) == _brigade_on_site_query(db).count()

    row = body["on_site"][0]
    assert set(row) == {"tabno", "fio", "position", "corpus", "room_number", "bed_code", "check_out", "arrival_status"}


def test_brigade_counters_consistent_with_arriving_list(api, h):
    body = api.get("/api/foreman/brigade", headers=h["f1"]).json()
    counters = body["counters"]
    assert counters["arriving"] == len(body["arriving"])
    assert counters["pending"] == sum(1 for a in body["arriving"] if a["status"] == "pending")
    assert counters["unplaced"] == sum(1 for a in body["arriving"] if a["status"] == "unplaced")


def test_brigade_unplaced_notification_shows_up_when_employee_matches(api, h, db):
    from app.models import Employee

    emp = (
        db.query(Employee)
        .filter(Employee.department == BRIGADE_DEPARTMENT, Employee.shift == BRIGADE_SHIFT, Employee.camp == CAMP_PIONEER)
        .first()
    )
    assert emp is not None
    db.add(Notification(
        role="manager", tabno=emp.tabno, fio=emp.fio, code="NO_BED_IN_CAMP",
        message="тестовая причина нехватки мест", camp=CAMP_PIONEER, status="новое",
    ))
    db.commit()

    body = api.get("/api/foreman/brigade", headers=h["f1"]).json()
    unplaced = [a for a in body["arriving"] if a["status"] == "unplaced" and a["tabno"] == emp.tabno]
    assert unplaced, "ожидался unplaced-кандидат в бригаде"
    assert unplaced[0]["reason"] == "тестовая причина нехватки мест"
    assert body["counters"]["unplaced"] >= 1


def test_brigade_date_query_param_changes_response_date(api, h):
    future = (get_demo_today() + timedelta(days=3)).isoformat()
    resp = api.get("/api/foreman/brigade", headers=h["f1"], params={"date": future})
    assert resp.status_code == 200, resp.text
    assert resp.json()["date"] == future


# ---------------------------------------------------------------------------
# POST /api/foreman/arrivals/{stay_id}
# ---------------------------------------------------------------------------


def test_mark_arrival_arrived(api, h, db):
    stay = _first_brigade_stay(db)
    resp = api.post(f"/api/foreman/arrivals/{stay.id}", headers=h["f1"], json={"status": "arrived"})
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"stay_id": stay.id, "arrival_status": "arrived"}


def test_mark_arrival_not_arrived_notifies_commandant(api, h, db):
    stay = _first_brigade_stay(db)
    resp = api.post(
        f"/api/foreman/arrivals/{stay.id}", headers=h["f1"],
        json={"status": "not_arrived", "comment": "не вышел на смену"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["arrival_status"] == "not_arrived"

    notif = db.query(Notification).filter(Notification.code == "BRIGADE_NOT_ARRIVED", Notification.tabno == stay.tabno).first()
    assert notif is not None
    assert notif.camp == CAMP_PIONEER
    assert "не вышел на смену" in notif.message


def test_mark_arrival_for_foreign_brigade_returns_403(api, h, db):
    stay = _foreign_brigade_stay(db)
    resp = api.post(f"/api/foreman/arrivals/{stay.id}", headers=h["f1"], json={"status": "arrived"})
    assert resp.status_code == 403
    assert resp.json()["code"] == "FOREIGN_BRIGADE"


def test_mark_arrival_before_check_in_returns_409(api, h, db):
    today = get_demo_today()
    stay = Stay(
        bed_id=_free_bed_id(db), tabno="9970", fio="Будущий Сотрудник", gender="М",
        department=BRIGADE_DEPARTMENT, position="Оператор", shift=BRIGADE_SHIFT, kind="Сотрудник",
        check_in=today + timedelta(days=2), check_out=today + timedelta(days=20), approval_status="approved",
    )
    db.add(stay)
    db.commit()
    db.refresh(stay)

    resp = api.post(f"/api/foreman/arrivals/{stay.id}", headers=h["f1"], json={"status": "arrived"})
    assert resp.status_code == 409
    assert resp.json()["code"] == "TOO_EARLY"


def test_mark_arrival_not_found_returns_404(api, h):
    resp = api.post("/api/foreman/arrivals/999999", headers=h["f1"], json={"status": "arrived"})
    assert resp.status_code == 404
    assert resp.json()["code"] == "NOT_FOUND"


def test_mark_arrival_bad_status_returns_422(api, h, db):
    stay = _first_brigade_stay(db)
    resp = api.post(f"/api/foreman/arrivals/{stay.id}", headers=h["f1"], json={"status": "nonsense"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "BAD_STATUS"


# ---------------------------------------------------------------------------
# for_tabno в POST /api/requests
# ---------------------------------------------------------------------------


def test_foreman_creates_request_for_brigade_member(api, h, db):
    stay = _first_brigade_stay(db)
    resp = api.post(
        "/api/requests", headers=h["f1"],
        json={"category": "plumbing", "description": "Течёт кран", "for_tabno": stay.tabno},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["author_tabno"] == stay.tabno
    assert body["author_fio"] == stay.fio
    assert body["camp"] == CAMP_PIONEER

    ticket = db.get(RequestTicket, body["id"])
    assert ticket.filed_by_tabno == "9002"


def test_foreman_cannot_file_for_foreign_brigade_member(api, h, db):
    stay = _foreign_brigade_stay(db)
    resp = api.post(
        "/api/requests", headers=h["f1"],
        json={"category": "plumbing", "description": "Течёт кран", "for_tabno": stay.tabno},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "FOREIGN_BRIGADE"


def test_foreman_for_tabno_without_active_stay_returns_409(api, h):
    resp = api.post(
        "/api/requests", headers=h["f1"],
        json={"category": "plumbing", "description": "Течёт кран", "for_tabno": "0000000"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "NO_ACTIVE_STAY"


def test_worker_for_tabno_is_ignored(api, h):
    resp = api.post(
        "/api/requests", headers=h["w1002"],
        json={"category": "plumbing", "description": "Течёт кран", "for_tabno": "1082"},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["author_tabno"] == "1002"


# ---------------------------------------------------------------------------
# GET /api/foreman/requests
# ---------------------------------------------------------------------------


def test_foreman_requests_requires_role(api, h):
    resp = api.get("/api/foreman/requests", headers=h["c1"])
    assert resp.status_code == 403


def test_foreman_requests_lists_tickets_in_brigade_rooms(api, h, db):
    stay = _first_brigade_stay(db)
    created = api.post(
        "/api/requests", headers=h["f1"],
        json={"category": "door", "description": "Не закрывается дверь", "for_tabno": stay.tabno},
    )
    assert created.status_code == 201, created.text
    ticket_id = created.json()["id"]

    resp = api.get("/api/foreman/requests", headers=h["f1"])
    assert resp.status_code == 200, resp.text
    assert ticket_id in [r["id"] for r in resp.json()]


# ---------------------------------------------------------------------------
# Уведомления мастеру: approve/reject, смена статуса заявки
# ---------------------------------------------------------------------------


def _pending_brigade_stay(db, tabno: str) -> Stay:
    today = get_demo_today()
    stay = Stay(
        bed_id=_free_bed_id(db), tabno=tabno, fio="Тестов Тест", gender="М",
        department=BRIGADE_DEPARTMENT, position="Оператор", shift=BRIGADE_SHIFT, kind="Сотрудник",
        check_in=today, check_out=today + timedelta(days=10), approval_status="pending_commandant",
    )
    db.add(stay)
    db.commit()
    db.refresh(stay)
    return stay


def test_approve_pending_brigade_stay_notifies_foreman(api, h, db):
    stay = _pending_brigade_stay(db, "9980")
    resp = api.post(f"/api/approvals/{stay.id}/approve", headers=h["c1"])
    assert resp.status_code == 200, resp.text

    notif = (
        db.query(WorkerNotification)
        .filter(WorkerNotification.tabno == "9002", WorkerNotification.kind == "brigade_stay_approved")
        .order_by(WorkerNotification.created_at.desc())
        .first()
    )
    assert notif is not None
    assert "9980" in notif.text


def test_reject_pending_brigade_stay_notifies_foreman(api, h, db):
    stay = _pending_brigade_stay(db, "9981")
    resp = api.post(f"/api/approvals/{stay.id}/reject", headers=h["c1"])
    assert resp.status_code == 200, resp.text

    notif = (
        db.query(WorkerNotification)
        .filter(WorkerNotification.tabno == "9002", WorkerNotification.kind == "brigade_stay_rejected")
        .order_by(WorkerNotification.created_at.desc())
        .first()
    )
    assert notif is not None


def test_request_status_change_in_brigade_room_notifies_foreman(api, h, db):
    stay = _first_brigade_stay(db)
    created = api.post(
        "/api/requests", headers=h["f1"],
        json={"category": "electricity", "description": "Не горит свет", "for_tabno": stay.tabno},
    )
    ticket_id = created.json()["id"]

    resp = api.patch(f"/api/requests/{ticket_id}", headers=h["c1"], json={"status": "in_progress"})
    assert resp.status_code == 200, resp.text

    notif = (
        db.query(WorkerNotification)
        .filter(WorkerNotification.tabno == "9002", WorkerNotification.kind == "brigade_request_done")
        .order_by(WorkerNotification.created_at.desc())
        .first()
    )
    assert notif is not None
    assert str(ticket_id) in notif.payload


# ---------------------------------------------------------------------------
# Шина живых событий (app.services.events) — напрямую, без HTTP SSE-потока
# ---------------------------------------------------------------------------


def test_events_bus_delivers_only_to_matching_camp():
    sub_pioneer = events_service.subscribe(CAMP_PIONEER)
    sub_2700 = events_service.subscribe("Лагерь 2700")
    sub_manager = events_service.subscribe(None)
    try:
        events_service.publish("wave_uploaded", CAMP_PIONEER, {"run_id": 1})

        event_type, data = sub_pioneer.inbox.get(timeout=1)
        assert event_type == "wave_uploaded"
        assert '"run_id": 1' in data

        assert sub_2700.inbox.empty(), "подписчик другого лагеря не должен получить событие"

        event_type, _ = sub_manager.inbox.get(timeout=1)
        assert event_type == "wave_uploaded"
    finally:
        events_service.unsubscribe(sub_pioneer)
        events_service.unsubscribe(sub_2700)
        events_service.unsubscribe(sub_manager)


def test_events_bus_demo_reset_goes_to_every_camp():
    sub_pioneer = events_service.subscribe(CAMP_PIONEER)
    sub_2700 = events_service.subscribe("Лагерь 2700")
    try:
        events_service.publish("demo_reset", None, {})
        assert sub_pioneer.inbox.get(timeout=1)[0] == "demo_reset"
        assert sub_2700.inbox.get(timeout=1)[0] == "demo_reset"
    finally:
        events_service.unsubscribe(sub_pioneer)
        events_service.unsubscribe(sub_2700)
