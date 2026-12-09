"""HTTP-тесты уведомлений вахтовику (/api/me/notifications) и их создания
при подтверждении/отклонении размещения комендантом (approvals). Контракт —
docs/api-new.md.

Изолированная тестовая БД (tmp_path) + отдельное FastAPI-приложение — по
образцу test_allocation_routes.py (нужны allocation + approvals роутеры,
чтобы получить хотя бы одно размещение в статусе pending_commandant).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import Base, get_db, make_engine
from app.errors import ApiError
from app.models import WorkerNotification
from app.routers import allocation as allocation_router
from app.routers import approvals as approvals_router
from app.routers import auth as auth_router
from app.routers import notifications as notifications_router
from seed import DATA_DIR, seed_database

WAVE_DIR = DATA_DIR / "Списки_на_вахту_Excel"


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = make_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    seed_database(session, DATA_DIR)

    app = FastAPI()

    @app.exception_handler(ApiError)
    def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)

    app.include_router(auth_router.router)
    app.include_router(allocation_router.router)
    app.include_router(approvals_router.router)
    app.include_router(notifications_router.router)
    app.dependency_overrides[get_db] = lambda: session

    with TestClient(app) as test_client:
        yield test_client

    session.close()


def _login(client: TestClient, tabno: str, pin: str) -> dict:
    resp = client.post("/auth/login", json={"tabno": tabno, "pin": pin})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _commandant_headers(client: TestClient) -> dict:
    return _login(client, "9001", "2345")  # комендант Пионерского лагеря


def _wave_paths() -> list[Path]:
    return sorted(WAVE_DIR.glob("Вахта_*.xlsx"))


def _upload_wave(client: TestClient, headers: dict, wave_path: Path) -> dict:
    with open(wave_path, "rb") as f:
        resp = client.post(
            "/api/shifts/upload",
            headers=headers,
            files={"file": (wave_path.name, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _upload_wave_with_pending(client: TestClient, headers: dict) -> None:
    # См. test_allocation_routes.py — первые 4 волны дают хотя бы одно
    # pending_commandant размещение в Пионерском лагере.
    for wave_path in _wave_paths()[:4]:
        _upload_wave(client, headers, wave_path)


def _first_pending_stay(client: TestClient, headers: dict) -> dict:
    pending = client.get("/api/approvals", headers=headers).json()
    assert pending, "ожидалось хотя бы одно pending_commandant размещение"
    return pending[0]


# ---------------------------------------------------------------------------
# GET/POST /api/me/notifications — happy path чтения/отметки прочитанным
# ---------------------------------------------------------------------------


def test_list_notifications_requires_worker_role(client):
    headers = _commandant_headers(client)
    resp = client.get("/api/me/notifications", headers=headers)
    assert resp.status_code == 403


def test_unread_count_and_mark_read(client):
    # Независимо от approvals/requests — напрямую заводим уведомления
    # тестовому вахтовику 1002, чтобы проверить сами эндпоинты чтения.
    worker_headers = _login(client, "1002", "1235")
    session = client.app.dependency_overrides[get_db]()
    session.add(WorkerNotification(tabno="1002", kind="booking_cancelled", text="Тест 1"))
    session.add(WorkerNotification(tabno="1002", kind="booking_cancelled", text="Тест 2"))
    session.commit()

    before = client.get("/api/me/notifications/unread-count", headers=worker_headers).json()
    assert before["unread_count"] >= 2

    notifs = client.get("/api/me/notifications", headers=worker_headers).json()
    unread = [n for n in notifs if not n["is_read"]]
    assert len(unread) == before["unread_count"]

    mark_resp = client.post(f"/api/me/notifications/{unread[0]['id']}/read", headers=worker_headers)
    assert mark_resp.status_code == 200, mark_resp.text
    assert mark_resp.json() == {"id": unread[0]["id"], "is_read": True}

    after_read = client.get("/api/me/notifications/unread-count", headers=worker_headers).json()
    assert after_read["unread_count"] == before["unread_count"] - 1


def test_mark_read_not_found_returns_404(client):
    headers = _login(client, "1002", "1235")
    resp = client.post("/api/me/notifications/999999/read", headers=headers)
    assert resp.status_code == 404
    assert resp.json()["code"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# approve/reject создают WorkerNotification
# ---------------------------------------------------------------------------


def test_approve_stay_creates_worker_notification(client):
    headers = _commandant_headers(client)
    _upload_wave_with_pending(client, headers)
    pending = _first_pending_stay(client, headers)

    resp = client.post(f"/api/approvals/{pending['stay_id']}/approve", headers=headers)
    assert resp.status_code == 200, resp.text

    # Проверяем напрямую через модель (у сотрудника может не быть логина).
    session = client.app.dependency_overrides[get_db]()
    notif = (
        session.query(WorkerNotification)
        .filter(WorkerNotification.tabno == pending["tabno"], WorkerNotification.kind == "stay_approved")
        .order_by(WorkerNotification.created_at.desc())
        .first()
    )
    assert notif is not None
    assert pending["bed_code"] in notif.text


def test_reject_stay_creates_worker_notification(client):
    headers = _commandant_headers(client)
    _upload_wave_with_pending(client, headers)
    pending = _first_pending_stay(client, headers)
    tabno = pending["tabno"]

    resp = client.post(f"/api/approvals/{pending['stay_id']}/reject", headers=headers)
    assert resp.status_code == 200, resp.text

    session = client.app.dependency_overrides[get_db]()
    notif = (
        session.query(WorkerNotification)
        .filter(WorkerNotification.tabno == tabno, WorkerNotification.kind == "stay_rejected")
        .order_by(WorkerNotification.created_at.desc())
        .first()
    )
    assert notif is not None
    assert notif.text  # либо предложена новая койка, либо не нашлось места — в обоих случаях текст непустой
