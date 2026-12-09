import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_demo_today
from app.db import Base, get_db, make_engine
from app.models import Booking, Employee, SportFacility, SportSession, User
from app.routers import auth as auth_router
from app.routers import sport as sport_router
from seed import DATA_DIR, seed_database

DEMO_TODAY = get_demo_today()  # date(2026, 12, 10) если не переопределено env


@pytest.fixture(scope="module")
def engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("sport_db") / "test.db"
    eng = make_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=eng)
    SessionMaker = sessionmaker(bind=eng)
    with SessionMaker() as session:
        seed_database(session, DATA_DIR)
    return eng


@pytest.fixture(scope="module")
def client(engine):
    SessionMaker = sessionmaker(bind=engine)

    test_app = FastAPI()
    test_app.include_router(auth_router.router)
    test_app.include_router(sport_router.router)

    def _get_db():
        # Новая сессия на каждый вызов (как настоящий get_db) — важно для
        # теста конкурентности: разные потоки не делят один Session/коннект.
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = _get_db
    return TestClient(test_app)


def _login(client, tabno, pin):
    resp = client.post("/auth/login", json={"tabno": tabno, "pin": pin})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# GET /api/me
# ---------------------------------------------------------------------------

def test_get_me_worker_with_employee_and_stay(client):
    headers = _login(client, "1001", "1234")
    resp = client.get("/api/me", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["tabno"] == "1001"
    assert data["role"] == "worker"
    assert data["department"] is not None
    # У 1001 должна быть запись о расселении на демо-дату (если нет активной
    # стэй, поле stay просто null — не ошибка).
    assert "stay" in data


def test_get_me_commandant_without_employee_record(client):
    headers = _login(client, "9001", "2345")
    resp = client.get("/api/me", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["tabno"] == "9001"
    assert data["role"] == "commandant"
    assert data["department"] is None
    assert data["stay"] is None


# ---------------------------------------------------------------------------
# GET /api/sport/schedule
# ---------------------------------------------------------------------------

def test_schedule_for_worker_uses_own_camp(client):
    headers = _login(client, "1001", "1234")
    resp = client.get("/api/sport/schedule", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["camp"] == "Пионерский лагерь"
    assert len(data["schedule"]) > 0
    first = data["schedule"][0]
    assert set(["date", "weekday", "start_time", "end_time", "facility_name",
                "session_type", "capacity", "booked", "free", "session_id"]) <= set(first.keys())
    # Все 7 дней окна должны быть покрыты (т.к. фитнес-зал работает каждый день).
    dates = {row["date"] for row in data["schedule"]}
    assert len(dates) == 7


def test_schedule_manager_requires_camp_param(client):
    headers = _login(client, "9004", "5678")
    resp = client.get("/api/sport/schedule", headers=headers)
    assert resp.status_code == 400

    resp2 = client.get("/api/sport/schedule", params={"camp": "Лагерь 2700"}, headers=headers)
    assert resp2.status_code == 200, resp2.text
    assert resp2.json()["camp"] == "Лагерь 2700"


def test_schedule_worker_cannot_request_other_camp(client):
    headers = _login(client, "1001", "1234")
    resp = client.get("/api/sport/schedule", params={"camp": "Лагерь 2700"}, headers=headers)
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# POST /api/sport/bookings, GET /api/me/bookings, DELETE /api/sport/bookings/{id}
# ---------------------------------------------------------------------------

def test_booking_lifecycle_for_worker(client, engine):
    headers = _login(client, "1001", "1234")

    schedule = client.get("/api/sport/schedule", headers=headers).json()["schedule"]
    row = schedule[0]
    session_id = row["session_id"]
    booking_date = row["date"]

    # Не допускаем коллизии с тестом на конкурентность (другая фикстура
    # может переиспользовать ту же facility) — просто используем первую
    # свободную сессию.
    resp = client.post(
        "/api/sport/bookings", json={"session_id": session_id, "date": booking_date}, headers=headers
    )
    assert resp.status_code == 201, resp.text
    booking = resp.json()
    assert booking["session_id"] == session_id
    assert booking["status"] == "записан"

    # Повторная запись на то же занятие — конфликт.
    resp_dup = client.post(
        "/api/sport/bookings", json={"session_id": session_id, "date": booking_date}, headers=headers
    )
    assert resp_dup.status_code == 409

    # Моя запись видна в GET /api/me/bookings.
    mine = client.get("/api/me/bookings", headers=headers).json()
    assert any(b["id"] == booking["id"] for b in mine)

    # Отмена своей записи.
    resp_del = client.delete(f"/api/sport/bookings/{booking['id']}", headers=headers)
    assert resp_del.status_code == 200, resp_del.text
    assert resp_del.json()["status"] == "отменён"

    # После отмены можно записаться заново (отменённая не считается активной).
    resp_again = client.post(
        "/api/sport/bookings", json={"session_id": session_id, "date": booking_date}, headers=headers
    )
    assert resp_again.status_code == 201, resp_again.text


def test_booking_wrong_weekday_is_rejected(client):
    headers = _login(client, "1001", "1234")
    schedule = client.get("/api/sport/schedule", headers=headers).json()["schedule"]
    row = schedule[0]
    wrong_date = date.fromisoformat(row["date"]) + timedelta(days=1)
    resp = client.post(
        "/api/sport/bookings",
        json={"session_id": row["session_id"], "date": wrong_date.isoformat()},
        headers=headers,
    )
    assert resp.status_code == 400


def test_booking_forbidden_for_other_role(client):
    headers = _login(client, "9003", "4567")  # instructor
    resp = client.post(
        "/api/sport/bookings", json={"session_id": 1, "date": DEMO_TODAY.isoformat()}, headers=headers
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Инструктор: sessions / roster / attendance
# ---------------------------------------------------------------------------

def test_instructor_sessions_roster_and_attendance(client, engine):
    worker_headers = _login(client, "1001", "1234")
    instr_headers = _login(client, "9003", "4567")

    sessions = client.get(
        "/api/sport/sessions", params={"date": DEMO_TODAY.isoformat()}, headers=instr_headers
    ).json()
    assert isinstance(sessions, list)
    assert len(sessions) > 0
    session_id = sessions[0]["session_id"]

    # Воркер записывается на это конкретное занятие.
    resp = client.post(
        "/api/sport/bookings",
        json={"session_id": session_id, "date": DEMO_TODAY.isoformat()},
        headers=worker_headers,
    )
    # Может быть 409 если уже записан предыдущими тестами на то же занятие — не страшно,
    # для чистоты роутер-теста убеждаемся, что roster не пуст в любом случае ниже.
    assert resp.status_code in (201, 409)

    roster = client.get(
        f"/api/sport/sessions/{session_id}/roster",
        params={"date": DEMO_TODAY.isoformat()},
        headers=instr_headers,
    ).json()
    assert any(r["tabno"] == "1001" for r in roster)

    att_resp = client.post(
        f"/api/sport/sessions/{session_id}/attendance",
        json={"date": DEMO_TODAY.isoformat(), "tabno": "1001", "attended": True},
        headers=instr_headers,
    )
    assert att_resp.status_code == 200, att_resp.text
    assert att_resp.json()["attended"] is True

    roster_after = client.get(
        f"/api/sport/sessions/{session_id}/roster",
        params={"date": DEMO_TODAY.isoformat()},
        headers=instr_headers,
    ).json()
    mine = [r for r in roster_after if r["tabno"] == "1001"][0]
    assert mine["attended"] is True


def test_instructor_roster_forbidden_for_other_camp(client, engine):
    SessionMaker = sessionmaker(bind=engine)
    with SessionMaker() as session:
        other_camp_session = (
            session.query(SportSession)
            .join(SportFacility)
            .filter(SportFacility.camp == "Лагерь 2700")
            .first()
        )
        other_session_id = other_camp_session.id

    instr_headers = _login(client, "9003", "4567")  # Пионерский лагерь
    resp = client.get(
        f"/api/sport/sessions/{other_session_id}/roster",
        params={"date": DEMO_TODAY.isoformat()},
        headers=instr_headers,
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# Конкурентность: 1 место, 20 параллельных заявок -> 1 успех, 19 конфликтов.
# ---------------------------------------------------------------------------

def test_concurrent_bookings_respect_capacity(engine):
    """Готовим facility с ровно одним свободным местом (вручную занимаем все
    остальные через прямую вставку Booking), создаём 20 тестовых
    сотрудников+пользователей и шлём 20 параллельных POST /api/sport/bookings.
    Ровно один должен получить 2xx, остальные 19 — 409."""
    SessionMaker = sessionmaker(bind=engine)

    with SessionMaker() as setup_session:
        facility = SportFacility(
            name="Тестовый зал", camp="Пионерский лагерь", capacity_per_session=1, instructor="Тест",
        )
        setup_session.add(facility)
        setup_session.flush()

        from app.services.sport import weekday_label

        target_date = DEMO_TODAY
        session_obj = SportSession(
            facility_id=facility.id,
            weekday=weekday_label(target_date),
            start_time="10:00",
            end_time="11:00",
            session_type="Свободное посещение",
        )
        setup_session.add(session_obj)
        setup_session.flush()
        session_id = session_obj.id

        employees = []
        for i in range(20):
            tabno = f"T{900000 + i}"
            emp = Employee(
                tabno=tabno, fio=f"Тестовый Сотрудник {i}", gender="М", department="Тест",
                position="Тест", category="раб", camp="Пионерский лагерь", shift="7/7", wave_group="A",
            )
            setup_session.add(emp)
            employees.append((tabno, emp))
        setup_session.flush()

        import hashlib

        for tabno, _ in employees:
            user = User(
                tabno=tabno, pin_hash=hashlib.sha256(b"0000").hexdigest(), role="worker",
                fio=f"Тестовый Сотрудник {tabno}", camp="Пионерский лагерь",
            )
            setup_session.add(user)
        setup_session.flush()

        setup_session.commit()

    # Вместимость facility — 1, бронирований на target_date ещё нет, значит
    # свободно ровно 1 место — это и проверяет тест конкурентности ниже.
    test_app = FastAPI()
    test_app.include_router(auth_router.router)
    test_app.include_router(sport_router.router)

    def _get_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = _get_db
    thread_client = TestClient(test_app)

    def _book(tabno: str) -> int:
        login_resp = thread_client.post("/auth/login", json={"tabno": tabno, "pin": "0000"})
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        resp = thread_client.post(
            "/api/sport/bookings",
            json={"session_id": session_id, "date": target_date.isoformat()},
            headers=headers,
        )
        return resp.status_code

    tabnos = [tabno for tabno, _ in employees]
    with ThreadPoolExecutor(max_workers=20) as executor:
        statuses = list(executor.map(_book, tabnos))

    success = [s for s in statuses if s in (200, 201)]
    conflict = [s for s in statuses if s == 409]
    assert len(success) == 1, f"Ожидали ровно 1 успех, получили {statuses}"
    assert len(conflict) == 19, f"Ожидали ровно 19 конфликтов, получили {statuses}"

    with SessionMaker() as check_session:
        active = (
            check_session.query(Booking)
            .filter(
                Booking.session_id == session_id,
                Booking.booking_date == target_date,
                Booking.status != "отменён",
            )
            .count()
        )
        assert active == 1
