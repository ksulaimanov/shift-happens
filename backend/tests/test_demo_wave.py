"""Демо-файл data/demo/Вахта_демо.xlsx: загрузка сразу после seed даёт все сценарии показа,
а ошибки загрузки Excel читаются по-русски."""

from __future__ import annotations

from collections import Counter
from io import BytesIO
from pathlib import Path

import openpyxl
from test_allocation_routes import _commandant_headers, client  # noqa: F401 — фикстура client

DEMO = Path(__file__).resolve().parents[2] / "data" / "demo" / "Вахта_демо.xlsx"


def _upload(client, headers, name, content):
    return client.post("/api/shifts/upload", headers=headers, files={"file": (name, content, "application/octet-stream")})


def test_demo_wave_covers_all_scenarios(client):  # noqa: F811
    headers = _commandant_headers(client)
    resp = _upload(client, headers, DEMO.name, DEMO.read_bytes())
    assert resp.status_code == 200, resp.text
    run_id = resp.json()["run_id"]

    pending = client.get("/api/approvals", headers=headers).json()
    assert Counter(a["temp_reason"] for a in pending) == {"repair": 1, "new_employee": 2, "female_floor_full": 1}
    repair = next(a for a in pending if a["temp_reason"] == "repair")
    assert repair["home_bed"]["room_status"] == "на ремонте"
    assert repair["corpus"] == "П4"

    run = client.get(f"/api/allocation/{run_id}", headers=headers).json()
    assert run["kpi"]["placed"] >= 10

    # «не хватило мест» — Лагерь 2700, его видит комендант 9005 и руководитель через /latest
    manager = client.post("/auth/login", json={"tabno": "9004", "pin": "5678"}).json()["access_token"]
    latest = client.get("/api/allocation/latest", headers={"Authorization": f"Bearer {manager}"}).json()
    assert len(latest["unplaced"]) == 3 and all(u["reason"] for u in latest["unplaced"])

    # вахтовик 1002 не заезжает и не выезжает
    wb = openpyxl.load_workbook(DEMO)
    assert not any(str(r[1]) == "1002" for ws in wb for r in ws.iter_rows(min_row=5, values_only=True))


def test_upload_errors_are_russian(client):  # noqa: F811
    headers = _commandant_headers(client)

    def errors(name, content):
        r = _upload(client, headers, name, content)
        assert r.status_code == 400
        return " ".join(r.json()["errors"])

    assert "формате .xlsx" in errors("список.csv", b"a;b")
    assert "повреждён" in errors("список.xlsx", b"not a zip")

    def book(header):
        wb = openpyxl.Workbook()
        for name in ("Заезд", "Выезд"):
            ws = wb.create_sheet(name)
            ws.append(header)
            ws.append([1, "1", "Иванов", "М", "ЗИФ", "Аппаратчик", "Дневная", "Пионерский лагерь", "12.12.2026", "27.12.2026"])
        del wb["Sheet"]
        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()

    full = ["№", "Таб. №", "ФИО", "Пол", "Подразделение", "Должность", "Смена", "Лагерь", "Дата заезда", "Дата выезда"]
    assert "нет колонок: «Таб. №»" in errors("a.xlsx", book([c for c in full if c != "Таб. №"]))
    assert "строка заголовка" in errors("a.xlsx", book(["Таб. №", "ФИО"]))
    assert "нет листа «Заезд»" in errors("a.xlsx", _bytes(openpyxl.Workbook()))


def _bytes(wb):
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
