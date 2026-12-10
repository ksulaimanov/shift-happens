"""Нормализация и валидация листов «Заезд»/«Выезд» (allocation._parse_wave_sheet)
и построчные ошибки на /api/shifts/upload — найдено внешней проверкой на
v1.0.2-final. Правила allocate() (_bed_eligible и соседи) здесь не трогаются
и не тестируются заново — только разбор входного Excel.
"""

from __future__ import annotations

import sys
from datetime import date
from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import allocation as alloc
from app.db import Base, get_db, make_engine
from app.routers import allocation as allocation_router
from app.routers import auth as auth_router
from seed import DATA_DIR, seed_database

HEADER = ["№", "Таб. №", "ФИО", "Пол", "Подразделение", "Должность", "Смена", "Лагерь", "Дата заезда", "Дата выезда"]


def _sheet(rows: list[list]):
    """Лист openpyxl с заголовком + переданными строками данных."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER)
    for row in rows:
        ws.append(row)
    return ws


def _row(tabno="5001", fio="Тестов Тест", gender="Ж", department="ЗИФ", position="Инженер",
         shift="Дневная", camp="Пионерский лагерь", check_in="10.12.2026", check_out="20.12.2026"):
    return [None, tabno, fio, gender, department, position, shift, camp, check_in, check_out]


# ---------------------------------------------------------------------------
# 1. Пол
# ---------------------------------------------------------------------------

def test_gender_lowercase_and_spaces_normalized():
    ws = _sheet([_row(gender=" ж ")])
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].gender == "Ж"


def test_gender_latin_m_normalized():
    ws = _sheet([_row(gender="M")])  # латинская M
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].gender == "М"


def test_gender_unknown_value_rejected_with_row_number():
    ws = _sheet([_row(gender="X")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "пол" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# 2. Лагерь
# ---------------------------------------------------------------------------

def test_camp_trailing_space_and_case_normalized():
    ws = _sheet([_row(camp=" пионерский лагерь ")])
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].camp == "Пионерский лагерь"


def test_camp_unknown_rejected_with_row_and_options():
    ws = _sheet([_row(camp="Лагерь Икс")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    msg = next(m for m in exc.value.errors if "лагерь" in m)
    assert "строка 2" in msg
    assert "Пионерский лагерь" in msg and "Лагерь 2700" in msg


# ---------------------------------------------------------------------------
# 3. Смена
# ---------------------------------------------------------------------------

def test_shift_lowercase_and_spaces_normalized():
    ws = _sheet([_row(shift=" дневная ")])
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].shift == "Дневная"


def test_shift_unknown_rejected_with_row_number():
    ws = _sheet([_row(shift="Вечерняя")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "смен" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# 4. Пустой пол / даты наоборот
# ---------------------------------------------------------------------------

def test_empty_gender_rejected_with_row_number():
    ws = _sheet([_row(gender=None)])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "пол" in m for m in exc.value.errors)


def test_checkout_before_checkin_rejected():
    ws = _sheet([_row(check_in="20.12.2026", check_out="10.12.2026")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "раньше" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# 5. Пустые строки внутри списка
# ---------------------------------------------------------------------------

def test_fully_blank_row_is_skipped_silently():
    ws = _sheet([_row(tabno="5001"), [None] * 10, _row(tabno="5002")])
    people = alloc._parse_wave_sheet(ws, {})
    assert [p.tabno for p in people] == ["5001", "5002"]


def test_short_row_tuple_does_not_crash():
    """openpyxl может отдать укороченный кортеж для пустой строки — раньше
    row[1] на такой строке падал IndexError и ронял весь лист (см. задачу)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(HEADER)
    ws.append(_row(tabno="5001"))
    ws.append([None])  # короткая "пустая" строка
    ws.append(_row(tabno="5002"))
    people = alloc._parse_wave_sheet(ws, {})
    assert [p.tabno for p in people] == ["5001", "5002"]


def test_row_with_fio_but_no_tabno_is_an_error_not_silently_skipped():
    ws = _sheet([[None, None, "ФИО без таб.номера", "Ж", "ЗИФ", "Инженер", "Дневная",
                  "Пионерский лагерь", "10.12.2026", "20.12.2026"]])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "таб. №" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# 6. Форматы дат
# ---------------------------------------------------------------------------

def test_date_iso_format_accepted():
    ws = _sheet([_row(check_in="2026-12-10", check_out="2026-12-20")])
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].check_in == date(2026, 12, 10)
    assert people[0].check_out == date(2026, 12, 20)


def test_date_slash_format_accepted():
    ws = _sheet([_row(check_in="10/12/2026", check_out="20/12/2026")])
    people = alloc._parse_wave_sheet(ws, {})
    assert people[0].check_in == date(2026, 12, 10)


def test_date_garbage_rejected_with_row_and_column():
    ws = _sheet([_row(check_in="вторник")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert any("строка 2" in m and "Дата заезда" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# Все ошибки листа собираются сразу, не только первая
# ---------------------------------------------------------------------------

def test_all_row_errors_collected_at_once():
    ws = _sheet([_row(tabno="5001", gender="X"), _row(tabno="5002", shift="Вечерняя")])
    with pytest.raises(alloc.WaveValidationError) as exc:
        alloc._parse_wave_sheet(ws, {})
    assert len(exc.value.errors) == 2
    assert any("строка 2" in m for m in exc.value.errors)
    assert any("строка 3" in m for m in exc.value.errors)


# ---------------------------------------------------------------------------
# HTTP: регистр/пробелы в названиях листов, агрегированные ошибки обоих листов
# ---------------------------------------------------------------------------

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
    app.dependency_overrides[get_db] = lambda: session

    with TestClient(app) as test_client:
        yield test_client
    session.close()


def _commandant_headers(client: TestClient) -> dict:
    resp = client.post("/auth/login", json={"tabno": "9001", "pin": "2345"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _workbook_bytes(arrivals: list[list], departures: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "заезд "  # регистр и пробел — лист должен находиться всё равно
    ws1.append(HEADER)
    for row in arrivals:
        ws1.append(row)
    ws2 = wb.create_sheet(" ВЫЕЗД")
    ws2.append(HEADER)
    for row in departures:
        ws2.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_sheet_names_case_and_space_insensitive(client):
    headers = _commandant_headers(client)
    content = _workbook_bytes([], [])
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("volna.xlsx", BytesIO(content), "application/octet-stream")},
    )
    # Пустые (без строк данных) листы — не ошибка названия листа; если бы
    # регистронезависимый поиск не работал, здесь была бы ошибка "нет листа".
    assert resp.status_code != 400 or not any("нет листа" in e for e in resp.json().get("errors", []))


def test_upload_aggregates_errors_from_both_sheets(client):
    headers = _commandant_headers(client)
    content = _workbook_bytes(
        arrivals=[_row(tabno="5001", gender="X")],
        departures=[_row(tabno="5002", shift="Вечерняя")],
    )
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("volna.xlsx", BytesIO(content), "application/octet-stream")},
    )
    assert resp.status_code == 400
    errors = resp.json()["errors"]
    assert any("Заезд" in e and "пол" in e for e in errors)
    assert any("Выезд" in e and "смен" in e for e in errors)
