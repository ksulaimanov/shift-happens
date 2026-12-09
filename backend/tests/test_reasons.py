"""reason_code/reason_params: каждая причина расселения разбирается в код (иначе интерфейс
на кыргызском не сможет её перевести)."""

from __future__ import annotations

import sys
from pathlib import Path

from test_allocation_routes import _commandant_headers, client  # noqa: F401 — фикстура client

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import allocation as A
from app.services.reasons import assignment_reason, unplaced_reason, worker_notification

SOURCE = Path(__file__).resolve().parents[2] / "data" / "source"
DEMO = Path(__file__).resolve().parents[2] / "data" / "demo" / "Вахта_демо.xlsx"


def test_all_case_waves_have_reason_codes():
    """Все волны кейса подряд: у каждого размещения и каждого «не хватило мест» есть код."""
    state = A.build_initial_state(SOURCE)
    seen = set()
    for wave in sorted((SOURCE / "Списки_на_вахту_Excel").glob("Вахта_*.xlsx")):
        arrivals, departures = A.load_wave_excel(wave, state.employees)
        assignments, unplaced, _ = A.allocate(arrivals, departures, state)
        for a in assignments:
            code = assignment_reason(a.reason)["reason_code"]
            assert code, f"{wave.name}: нет кода для причины: {a.reason}"
            seen.add(code)
        for u in unplaced:
            assert unplaced_reason(u.reason)["reason_code"], f"{wave.name}: нет кода для: {u.reason}"
        A.apply_assignments(state, departures, assignments)
    assert {"home_bed", "choice"} <= seen


def test_known_reason_codes_and_params():
    assert assignment_reason("закреплённая койка П1-201-1") == {"reason_code": "home_bed", "reason_params": {"bed": "П1-201-1"}}
    r = assignment_reason("комната П2-308 на ремонте, временно в П4 до возвращения на П2-308-1")
    assert r["reason_code"] == "repair_p4" and r["reason_params"] == {"room": "П2-308", "bed": "П2-308-1"}
    r = assignment_reason("новый сотрудник, подселён к коллегам по подразделению и должности; корпус П2 соответствует подразделению «ЗИФ»; комната не пустая (занято мест: 1)")
    assert r["reason_code"] == "new_colleagues" and r["reason_params"]["filled"] == 1 and r["reason_params"]["department"] == "ЗИФ"
    assert assignment_reason("женский этаж П3 полон, временно комната П4-111 в П4 (на время проживания помечена женской)")["reason_code"] == "female_p4"
    assert assignment_reason("что-то новое") == {"reason_code": None, "reason_params": {}}
    assert unplaced_reason("В Лагере 2700 нет свободных мест для ночной смены: сотруднику X (таб. № 1) не нашлось койки.")["reason_params"] == {"camp": "Лагерь 2700", "shift": "Ночная"}
    assert worker_notification("stay_approved", '{"bed_code": "П1-201-1"}')["reason_code"] == "stay_approved"


def test_demo_wave_api_has_reason_codes(client):  # noqa: F811
    headers = _commandant_headers(client)
    resp = client.post("/api/shifts/upload", headers=headers, files={"file": (DEMO.name, DEMO.read_bytes(), "application/octet-stream")})
    assert resp.status_code == 200, resp.text
    run = client.get(f"/api/allocation/{resp.json()['run_id']}", headers=headers).json()
    assert run["stays"] and all(s["reason_code"] for s in run["stays"])
    # «не хватило мест» бригады Л2 видят комендант Лагеря 2700 и руководитель, не комендант Пионерского лагеря
    manager = client.post("/auth/login", json={"tabno": "9004", "pin": "5678"}).json()["access_token"]
    both = client.get(f"/api/allocation/{resp.json()['run_id']}", headers={"Authorization": f"Bearer {manager}"}).json()
    assert both["unplaced"] and all(u["reason_code"] for u in both["unplaced"])
    pending = client.get("/api/approvals", headers=headers).json()
    assert pending and all(a["reason_code"] for a in pending)
    rejected = client.post(f"/api/approvals/{pending[0]['stay_id']}/reject", headers=headers).json()
    assert rejected.get("reason_code") or rejected["unplaced"]["reason_code"]
