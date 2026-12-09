"""HTTP-тесты заявок на обслуживание (/api/requests, /api/me/requests):
создание, список по лагерю/статусу, переходы статусов, история и
уведомление автору при смене статуса. Контракт — docs/api-new.md.

Изолированная тестовая БД (tmp_path) + отдельное FastAPI-приложение,
собранное из auth + requests + notifications — по образцу
test_allocation_routes.py.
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
from app.routers import notifications as notifications_router
from app.routers import requests as requests_router
from app.routers import auth as auth_router
from seed import DATA_DIR, seed_database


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
    app.include_router(requests_router.router)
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


def _worker_headers(client: TestClient) -> dict:
    return _login(client, "1002", "1235")  # живёт в П1-201-1 на DEMO_TODAY


def _commandant_headers(client: TestClient) -> dict:
    return _login(client, "9001", "2345")  # комендант Пионерского лагеря


def _other_commandant_headers(client: TestClient) -> dict:
    return _login(client, "9005", "2346")  # комендант Лагеря 2700


def _manager_headers(client: TestClient) -> dict:
    return _login(client, "9004", "5678")  # руководитель, оба лагеря


# ---------------------------------------------------------------------------
# POST /api/requests
# ---------------------------------------------------------------------------


def test_create_request_as_worker_with_active_stay(client):
    headers = _worker_headers(client)
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "plumbing", "description": "Течёт кран", "urgency": "urgent"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["camp"] == "Пионерский лагерь"
    assert body["room"] == "П1-201"
    assert body["author_tabno"] == "1002"
    assert body["category_label"] == "Сантехника и горячая вода"
    assert body["status"] == "new"
    assert body["history"] == []


def test_create_request_default_urgency_is_normal(client):
    headers = _worker_headers(client)
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "other", "description": "Что-то не так"},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["urgency"] == "normal"


def test_create_request_without_active_stay_returns_409(client):
    # 1001 — зарегистрирован как worker, но без активного проживания на DEMO_TODAY.
    headers = _login(client, "1001", "1234")
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "plumbing", "description": "Течёт кран"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "NO_ACTIVE_STAY"


def test_create_request_bad_category_returns_422(client):
    headers = _worker_headers(client)
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "nonsense", "description": "Что-то"},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "BAD_CATEGORY"


def test_create_request_empty_description_returns_422(client):
    headers = _worker_headers(client)
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "plumbing", "description": "   "},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "EMPTY_DESCRIPTION"


def test_commandant_cannot_create_request(client):
    headers = _commandant_headers(client)
    resp = client.post(
        "/api/requests", headers=headers,
        json={"category": "plumbing", "description": "Течёт кран"},
    )
    assert resp.status_code == 403


# ---------------------------------------------------------------------------
# GET /api/me/requests
# ---------------------------------------------------------------------------


def test_my_requests_lists_only_own_newest_first(client):
    headers = _worker_headers(client)
    client.post("/api/requests", headers=headers, json={"category": "plumbing", "description": "Первая"})
    second = client.post("/api/requests", headers=headers, json={"category": "door", "description": "Вторая"})
    assert second.status_code == 201

    resp = client.get("/api/me/requests", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    # Демо-заявка от 1002 (seed) + 2 новых из этого теста.
    assert len(body) >= 3
    assert all(r["author_tabno"] == "1002" for r in body)
    assert body[0]["description"] == "Вторая"  # новые сверху


# ---------------------------------------------------------------------------
# GET /api/requests — зона видимости по лагерю
# ---------------------------------------------------------------------------


def test_commandant_sees_only_own_camp(client):
    headers = _commandant_headers(client)
    resp = client.get("/api/requests", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body, "ожидались демо-заявки Пионерского лагеря"
    assert all(r["camp"] == "Пионерский лагерь" for r in body)


def test_commandant_foreign_camp_query_is_forbidden(client):
    headers = _commandant_headers(client)
    resp = client.get("/api/requests", headers=headers, params={"camp": "Лагерь 2700"})
    assert resp.status_code == 403
    assert resp.json()["code"] == "FOREIGN_CAMP"


def test_commandant_does_not_see_other_camp_requests_without_camp_param(client):
    headers = _other_commandant_headers(client)
    resp = client.get("/api/requests", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body, "ожидалась демо-заявка Лагеря 2700"
    assert all(r["camp"] == "Лагерь 2700" for r in body)


def test_manager_sees_both_camps_and_can_filter(client):
    headers = _manager_headers(client)
    resp = client.get("/api/requests", headers=headers)
    assert resp.status_code == 200
    camps = {r["camp"] for r in resp.json()}
    assert camps == {"Пионерский лагерь", "Лагерь 2700"}

    filtered = client.get("/api/requests", headers=headers, params={"camp": "Лагерь 2700"})
    assert filtered.status_code == 200
    assert {r["camp"] for r in filtered.json()} == {"Лагерь 2700"}


def test_status_filter(client):
    headers = _manager_headers(client)
    resp = client.get("/api/requests", headers=headers, params={"status": "rejected"})
    assert resp.status_code == 200
    body = resp.json()
    assert body
    assert all(r["status"] == "rejected" for r in body)


def test_bad_status_filter_returns_422(client):
    headers = _manager_headers(client)
    resp = client.get("/api/requests", headers=headers, params={"status": "nonsense"})
    assert resp.status_code == 422
    assert resp.json()["code"] == "BAD_STATUS"


# ---------------------------------------------------------------------------
# PATCH /api/requests/{id} — переходы, история, уведомление
# ---------------------------------------------------------------------------


def _create_ticket(client: TestClient, worker_headers: dict) -> int:
    resp = client.post(
        "/api/requests", headers=worker_headers,
        json={"category": "plumbing", "description": "Течёт кран"},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_allowed_transition_updates_status_history_and_notifies(client):
    worker_headers = _worker_headers(client)
    commandant_headers = _commandant_headers(client)
    ticket_id = _create_ticket(client, worker_headers)

    resp = client.patch(
        f"/api/requests/{ticket_id}", headers=commandant_headers,
        json={"status": "in_progress", "assignee": "Сантехник Асан", "commandant_comment": "Придём после обеда"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "in_progress"
    assert body["assignee"] == "Сантехник Асан"
    assert len(body["history"]) == 1
    event = body["history"][0]
    assert event["status"] == "in_progress"
    assert event["comment"] == "Придём после обеда"
    assert event["changed_by"] == "9001"
    assert event["changed_by_fio"] == "Нурланов Эрлан (комендант Пионерского лагеря)"

    notif_resp = client.get("/api/me/notifications", headers=worker_headers)
    assert notif_resp.status_code == 200, notif_resp.text
    notifs = notif_resp.json()
    matching = [n for n in notifs if n["kind"] == "request_status_changed" and str(ticket_id) in n["payload"]]
    assert matching, "ожидалось уведомление о смене статуса заявки"
    assert "в работе" in matching[0]["text"]
    assert matching[0]["is_read"] is False


def test_disallowed_transition_returns_409(client):
    worker_headers = _worker_headers(client)
    commandant_headers = _commandant_headers(client)
    ticket_id = _create_ticket(client, worker_headers)

    # new -> done напрямую запрещён (минуя in_progress).
    resp = client.patch(
        f"/api/requests/{ticket_id}", headers=commandant_headers,
        json={"status": "done"},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "BAD_TRANSITION"


def test_transition_from_terminal_status_returns_409(client):
    worker_headers = _worker_headers(client)
    commandant_headers = _commandant_headers(client)
    ticket_id = _create_ticket(client, worker_headers)

    client.patch(f"/api/requests/{ticket_id}", headers=commandant_headers, json={"status": "rejected"})
    resp = client.patch(f"/api/requests/{ticket_id}", headers=commandant_headers, json={"status": "in_progress"})
    assert resp.status_code == 409
    assert resp.json()["code"] == "BAD_TRANSITION"


def test_patch_foreign_camp_request_returns_403(client):
    worker_headers = _worker_headers(client)
    ticket_id = _create_ticket(client, worker_headers)

    other_commandant_headers = _other_commandant_headers(client)
    resp = client.patch(
        f"/api/requests/{ticket_id}", headers=other_commandant_headers,
        json={"status": "in_progress"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "FOREIGN_CAMP"


def test_patch_not_found_returns_404(client):
    commandant_headers = _commandant_headers(client)
    resp = client.patch("/api/requests/999999", headers=commandant_headers, json={"status": "in_progress"})
    assert resp.status_code == 404
    assert resp.json()["code"] == "NOT_FOUND"


def test_worker_cannot_patch_request(client):
    worker_headers = _worker_headers(client)
    ticket_id = _create_ticket(client, worker_headers)
    resp = client.patch(f"/api/requests/{ticket_id}", headers=worker_headers, json={"status": "in_progress"})
    assert resp.status_code == 403


def test_multiple_transitions_accumulate_history(client):
    worker_headers = _worker_headers(client)
    commandant_headers = _commandant_headers(client)
    ticket_id = _create_ticket(client, worker_headers)

    client.patch(f"/api/requests/{ticket_id}", headers=commandant_headers, json={"status": "in_progress"})
    resp = client.patch(f"/api/requests/{ticket_id}", headers=commandant_headers, json={"status": "done"})
    assert resp.status_code == 200, resp.text
    history = resp.json()["history"]
    assert [e["status"] for e in history] == ["in_progress", "done"]
