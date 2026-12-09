"""Регрессионные тесты на три проблемы из аудита (docs/audit.md, №4, №5, №7):

- дубль таб. № внутри одного листа волны -> 400 с конкретным списком ошибок,
  без единой записи в БД;
- повторная загрузка той же волны -> 409 с понятным сообщением;
- "не хватило места" у новых сотрудников фильтруется по лагерю из строки
  Excel (Notification.camp), а не теряется/течёт между лагерями коменданта.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import openpyxl
from test_allocation_routes import (  # noqa: F401 — фикстура client + общие хелперы
    _commandant_headers,
    _first_wave_path,
    _manager_headers,
    _upload_wave,
    client,
)
from test_demo_wave import DEMO  # noqa: F401 — демо-файл со сценарием unplaced в Лагере 2700

_FULL_HEADER = ["№", "Таб. №", "ФИО", "Пол", "Подразделение", "Должность", "Смена",
                "Лагерь", "Дата заезда", "Дата выезда"]


def _wave_bytes(arrival_rows: list[list], departure_rows: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    for sheet_name, rows in (("Заезд", arrival_rows), ("Выезд", departure_rows)):
        ws = wb.create_sheet(sheet_name)
        ws.append(_FULL_HEADER)
        for row in rows:
            ws.append(row)
    del wb["Sheet"]
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _row(n, tabno, fio="Иванов Иван", gender="М", department="ЗИФ", position="Аппаратчик",
          shift="Дневная", camp="Пионерский лагерь", check_in="12.12.2026", check_out="27.12.2026"):
    return [n, tabno, fio, gender, department, position, shift, camp, check_in, check_out]


# ---------------------------------------------------------------------------
# Дубль таб. № внутри одного листа (аудит №5)
# ---------------------------------------------------------------------------


def test_duplicate_tabno_within_arrival_sheet_returns_400(client):  # noqa: F811
    headers = _commandant_headers(client)
    content = _wave_bytes(
        arrival_rows=[_row(1, "9999", fio="Первый Дубль"), _row(2, "9999", fio="Второй Дубль")],
        departure_rows=[_row(1, "8888")],
    )
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("dup.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 400, resp.text
    errors = resp.json()["errors"]
    assert any("Заезд" in e and "9999" in e and "несколько раз" in e for e in errors)


def test_duplicate_tabno_within_departure_sheet_returns_400(client):  # noqa: F811
    headers = _commandant_headers(client)
    content = _wave_bytes(
        arrival_rows=[_row(1, "7777")],
        departure_rows=[_row(1, "6666"), _row(2, "6666")],
    )
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("dup2.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 400, resp.text
    errors = resp.json()["errors"]
    assert any("Выезд" in e and "6666" in e and "несколько раз" in e for e in errors)


def test_same_tabno_in_both_sheets_is_not_a_duplicate(client):  # noqa: F811
    """Сменщик — одна и та же запись в "Заезд" И "Выезд" одной волны. Это
    легальный сценарий (сменщик уезжает, когда другой заезжает) и не должен
    приводить к ошибке дубля."""
    headers = _commandant_headers(client)
    content = _wave_bytes(
        arrival_rows=[_row(1, "5555", fio="Сменщик Заезжающий")],
        departure_rows=[_row(1, "5555", fio="Сменщик Заезжающий")],
    )
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("swap.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 200, resp.text


def test_duplicate_tabno_prevents_any_upload(client):  # noqa: F811
    """400 на дубль — значит не загружена ни одна запись этой волны, как и
    для остальных ошибок валидации этого роутера."""
    headers = _commandant_headers(client)
    content = _wave_bytes(
        arrival_rows=[_row(1, "4444"), _row(2, "4444")],
        departure_rows=[],
    )
    resp = client.post(
        "/api/shifts/upload", headers=headers,
        files={"file": ("dup3.xlsx", content, "application/octet-stream")},
    )
    assert resp.status_code == 400

    latest = client.get("/api/allocation/latest", headers=headers)
    assert latest.status_code == 200 and latest.json() is None  # ни одного прогона с файлом так и не появилось


# ---------------------------------------------------------------------------
# Повторная загрузка той же волны (аудит №4)
# ---------------------------------------------------------------------------


def test_reupload_same_wave_returns_409(client):  # noqa: F811
    headers = _commandant_headers(client)
    wave_path = _first_wave_path()

    first = _upload_wave(client, headers, wave_path)
    first_run_id = first["run_id"]

    with open(wave_path, "rb") as f:
        resp = client.post(
            "/api/shifts/upload", headers=headers,
            files={"file": (wave_path.name, f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
    assert resp.status_code == 409, resp.text
    errors = resp.json()["errors"]
    assert len(errors) == 1
    assert f"прогон № {first_run_id}" in errors[0]
    assert "уже загружен" in errors[0]

    # Повтор не должен был создать второй прогон или задвоить людей.
    latest = client.get("/api/allocation/latest", headers=headers).json()
    assert latest["run_id"] == first_run_id


def test_reupload_different_wave_is_not_blocked(client):  # noqa: F811
    """409 — только для той же самой волны; следующая волна по порядку
    (другой файл, другая дата) должна загружаться нормально."""
    from test_allocation_routes import _wave_paths

    headers = _commandant_headers(client)
    waves = _wave_paths()
    first = _upload_wave(client, headers, waves[0])
    second = _upload_wave(client, headers, waves[1])
    assert second["run_id"] != first["run_id"]


# ---------------------------------------------------------------------------
# Unplaced новых сотрудников фильтруется по лагерю из Excel (аудит №7)
# ---------------------------------------------------------------------------


def test_unplaced_new_employee_filtered_by_camp_from_excel(client):  # noqa: F811
    """Демо-файл содержит 3 новых сотрудников без мест в Лагере 2700
    (комендант 9005). Комендант Пионерского лагеря (9001) не должен видеть
    их в "не хватило мест" — раньше фильтр брал camp из Employee, которого
    у новых сотрудников нет, и показывал их всем комендантам."""
    pioneer_headers = _commandant_headers(client)  # 9001, Пионерский лагерь
    resp = client.post(
        "/api/shifts/upload", headers=pioneer_headers,
        files={"file": (DEMO.name, DEMO.read_bytes(), "application/octet-stream")},
    )
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]

    pioneer_view = client.get(f"/api/allocation/{run_id}", headers=pioneer_headers).json()
    assert pioneer_view["unplaced"] == []

    manager_headers = _manager_headers(client)
    manager_view = client.get(f"/api/allocation/{run_id}", headers=manager_headers).json()
    assert len(manager_view["unplaced"]) == 3
    assert all(u["code"] == "NO_BED_IN_CAMP" for u in manager_view["unplaced"])
