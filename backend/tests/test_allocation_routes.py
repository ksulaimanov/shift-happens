"""HTTP-тесты роутеров расселения: загрузка волны, просмотр прогона,
подтверждения коменданта, заселённость по корпусам.

Изолированная тестовая БД (tmp_path) + отдельное FastAPI-приложение,
собранное только из auth + роутеров этой зоны — app.main пока не подключает
их (это сделает ведущий агент отдельно), поэтому здесь не импортируется.
"""

from __future__ import annotations

import sys
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import Base, get_db, make_engine
from app.routers import allocation as allocation_router
from app.routers import approvals as approvals_router
from app.routers import auth as auth_router
from app.routers import occupancy as occupancy_router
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
    app.include_router(auth_router.router)
    app.include_router(allocation_router.router)
    app.include_router(approvals_router.router)
    app.include_router(occupancy_router.router)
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


def _manager_headers(client: TestClient) -> dict:
    return _login(client, "9004", "5678")  # руководитель, оба лагеря


def _wave_paths() -> list[Path]:
    return sorted(WAVE_DIR.glob("Вахта_*.xlsx"))


def _first_wave_path() -> Path:
    return _wave_paths()[0]


def _upload_wave(client: TestClient, headers: dict, wave_path: Path) -> dict:
    with open(wave_path, "rb") as f:
        resp = client.post(
            "/api/shifts/upload",
            headers=headers,
            files={"file": (wave_path.name, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _upload_first_wave(client: TestClient, headers: dict) -> dict:
    return _upload_wave(client, headers, _first_wave_path())


def _upload_wave_with_pending(client: TestClient, headers: dict) -> dict:
    """Первые несколько волн по демо-данным — чисто permanent (нет
    pending_commandant для Пионерского лагеря); temporary/new_employee для
    этого лагеря впервые появляется на 4-й волне. Прогоняем волны по
    порядку (как и в реальности — каждая следующая зависит от состояния
    после предыдущей), чтобы получить хотя бы одну ожидающую запись."""
    waves = _wave_paths()[:4]
    result = None
    for wave_path in waves:
        result = _upload_wave(client, headers, wave_path)
    return result


# ---------------------------------------------------------------------------
# POST /api/shifts/upload
# ---------------------------------------------------------------------------


def test_upload_requires_auth(client):
    wave_path = _first_wave_path()
    with open(wave_path, "rb") as f:
        resp = client.post("/api/shifts/upload", files={"file": (wave_path.name, f, "application/octet-stream")})
    assert resp.status_code == 401  # HTTPBearer без заголовка -> "Not authenticated"


def test_upload_rejects_worker_role(client):
    headers = _login(client, "1001", "1234")  # worker
    wave_path = _first_wave_path()
    with open(wave_path, "rb") as f:
        resp = client.post(
            "/api/shifts/upload", headers=headers,
            files={"file": (wave_path.name, f, "application/octet-stream")},
        )
    assert resp.status_code == 403


def test_upload_wave_as_commandant(client):
    headers = _commandant_headers(client)
    body = _upload_first_wave(client, headers)
    assert body["arrivals"] > 0
    assert body["departures"] > 0
    assert body["placed"] + body["unplaced"] == body["arrivals"]
    assert isinstance(body["run_id"], int)


def test_upload_bad_file_returns_400_with_errors(client):
    headers = _commandant_headers(client)
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("not_excel.xlsx", BytesIO(b"this is not a real xlsx file"), "application/octet-stream")},
    )
    assert resp.status_code == 400
    assert "errors" in resp.json()
    assert len(resp.json()["errors"]) >= 1


def test_upload_missing_sheet_returns_400(client, tmp_path):
    import openpyxl

    headers = _commandant_headers(client)
    wb = openpyxl.Workbook()
    wb.active.title = "Заезд"
    bad_path = tmp_path / "wrong_sheets.xlsx"
    wb.save(bad_path)

    with open(bad_path, "rb") as f:
        resp = client.post(
            "/api/shifts/upload", headers=headers,
            files={"file": (bad_path.name, f, "application/octet-stream")},
        )
    assert resp.status_code == 400
    assert any("Выезд" in e for e in resp.json()["errors"])


# ---------------------------------------------------------------------------
# GET /api/allocation/{run_id}
# ---------------------------------------------------------------------------


def test_get_allocation_run(client):
    headers = _commandant_headers(client)
    upload = _upload_first_wave(client, headers)

    resp = client.get(f"/api/allocation/{upload['run_id']}", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["run_id"] == upload["run_id"]
    # Комендант Пионерского лагеря видит только свой лагерь — волна содержит
    # заезды в оба лагеря, поэтому тут будет часть от upload["placed"].
    for stay in body["stays"]:
        assert stay["camp"] == "Пионерский лагерь"
    assert 0 < len(body["stays"]) < upload["placed"]

    # Руководитель (camp=None) видит оба лагеря — сумма совпадает с upload.
    manager_headers = _manager_headers(client)
    full_resp = client.get(f"/api/allocation/{upload['run_id']}", headers=manager_headers)
    full_body = full_resp.json()
    assert len(full_body["stays"]) == upload["placed"]
    assert full_body["kpi"]["placed"] + full_body["kpi"]["pending"] == upload["placed"]


def test_get_allocation_run_not_found(client):
    headers = _manager_headers(client)
    resp = client.get("/api/allocation/999999", headers=headers)
    assert resp.status_code == 404


def test_manager_sees_both_camps(client):
    commandant_headers = _commandant_headers(client)
    upload = _upload_first_wave(client, commandant_headers)

    manager_headers = _manager_headers(client)
    resp = client.get(f"/api/allocation/{upload['run_id']}", headers=manager_headers)
    assert resp.status_code == 200
    camps = {stay["camp"] for stay in resp.json()["stays"]}
    assert camps <= {"Пионерский лагерь", "Лагерь 2700"}


# ---------------------------------------------------------------------------
# GET /api/approvals, approve/reject
# ---------------------------------------------------------------------------


def test_list_approvals_only_pending_and_own_camp(client):
    headers = _commandant_headers(client)
    _upload_first_wave(client, headers)

    resp = client.get("/api/approvals", headers=headers)
    assert resp.status_code == 200, resp.text
    for item in resp.json():
        assert item["camp"] == "Пионерский лагерь"
        assert "stay_id" in item and "assignment_type" in item


def test_approvals_camp_mismatch_is_forbidden(client):
    headers = _commandant_headers(client)
    resp = client.get("/api/approvals", headers=headers, params={"camp": "Лагерь 2700"})
    assert resp.status_code == 403


def test_approve_stay(client):
    headers = _commandant_headers(client)
    _upload_wave_with_pending(client, headers)

    pending = client.get("/api/approvals", headers=headers).json()
    assert pending, "ожидалось хотя бы одно pending_commandant размещение в первой волне"
    stay_id = pending[0]["stay_id"]

    resp = client.post(f"/api/approvals/{stay_id}/approve", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["approval_status"] == "approved"

    still_pending = client.get("/api/approvals", headers=headers).json()
    assert all(item["stay_id"] != stay_id for item in still_pending)


def test_manager_cannot_approve(client):
    commandant_headers = _commandant_headers(client)
    _upload_wave_with_pending(client, commandant_headers)
    pending = client.get("/api/approvals", headers=commandant_headers).json()
    assert pending

    manager_headers = _manager_headers(client)
    resp = client.post(f"/api/approvals/{pending[0]['stay_id']}/approve", headers=manager_headers)
    assert resp.status_code == 403


def test_reject_stay_returns_alternative_or_unplaced(client):
    headers = _commandant_headers(client)
    _upload_wave_with_pending(client, headers)

    pending = client.get("/api/approvals", headers=headers).json()
    assert pending
    stay_id = pending[0]["stay_id"]

    resp = client.post(f"/api/approvals/{stay_id}/reject", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert ("stay_id" in body and "approval_status" in body) or "unplaced" in body


# ---------------------------------------------------------------------------
# GET /api/occupancy
# ---------------------------------------------------------------------------


def test_occupancy_snapshot_commandant(client):
    headers = _commandant_headers(client)
    resp = client.get("/api/occupancy", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["buildings"], "ожидался хотя бы один корпус Пионерского лагеря"
    for b in body["buildings"]:
        assert b["camp"] == "Пионерский лагерь"
        assert b["free"] == b["total_beds"] - b["occupied"] - b["pending"]
    assert isinstance(body["rooms"], list)
    assert all(r["corpus"] for r in body["rooms"])


def test_occupancy_manager_both_camps(client):
    headers = _manager_headers(client)
    resp = client.get("/api/occupancy", headers=headers)
    assert resp.status_code == 200
    camps = {b["camp"] for b in resp.json()["buildings"]}
    assert camps == {"Пионерский лагерь", "Лагерь 2700"}


def test_occupancy_camp_filter(client):
    headers = _manager_headers(client)
    resp = client.get("/api/occupancy", headers=headers, params={"camp": "Лагерь 2700"})
    assert resp.status_code == 200
    camps = {b["camp"] for b in resp.json()["buildings"]}
    assert camps == {"Лагерь 2700"}
