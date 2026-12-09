"""Общие фикстуры для тестов нового API: полное приложение на изолированной БД."""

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
from app.routers import admin, allocation, approvals, auth, checks, foreman, notifications, occupancy, requests, rooms
from seed import DATA_DIR, seed_database


@pytest.fixture()
def db(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    seed_database(session, DATA_DIR)
    yield session
    session.close()


@pytest.fixture()
def api(db):
    app = FastAPI()

    @app.exception_handler(ApiError)
    def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)

    for module in (auth, allocation, approvals, occupancy, requests, notifications, checks, rooms, foreman):
        app.include_router(module.router)
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client


def login(api: TestClient, tabno: str, pin: str) -> dict:
    resp = api.post("/auth/login", json={"tabno": tabno, "pin": pin})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# логины демо: комендант Пионерского, комендант Лагеря 2700, руководитель, вахтовик 1002,
# мастер смены ЗИФ/Дневная (9002, Пионерский лагерь)
LOGINS = {
    "c1": ("9001", "2345"), "c2": ("9005", "2346"), "mgr": ("9004", "5678"),
    "w1002": ("1002", "1235"), "w1233": ("1233", "1236"), "f1": ("9002", "3456"),
}


@pytest.fixture()
def h(api):
    return {name: login(api, *creds) for name, creds in LOGINS.items()}
