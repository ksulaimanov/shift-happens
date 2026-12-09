"""Мелкие дополнения контракта: ФИО в истории заявки, latest без загрузок, предупреждение о порядке волн."""

from __future__ import annotations

from app.models import RequestStatusEvent


def test_history_has_changed_by_fio_or_null(api, h, db):
    rid = api.post("/api/requests", headers=h["w1002"], json={"category": "door", "description": "Замок"}).json()["id"]
    api.patch(f"/api/requests/{rid}", headers=h["c1"], json={"status": "in_progress"})
    db.add(RequestStatusEvent(request_id=rid, status="in_progress", comment=None, changed_by="0000"))
    db.add(RequestStatusEvent(request_id=rid, status="in_progress", comment=None, changed_by=None))
    db.commit()
    history = api.get("/api/me/requests", headers=h["w1002"]).json()[0]["history"]
    assert [e["changed_by_fio"] for e in history] == ["Нурланов Эрлан (комендант Пионерского лагеря)", None, None]


def test_latest_allocation_before_any_upload_is_null(api, h):
    for who in ("c1", "mgr"):
        resp = api.get("/api/allocation/latest", headers=h[who])
        assert resp.status_code == 200 and resp.json() is None


def _upload(api, headers, path):
    resp = api.post("/api/shifts/upload", headers=headers, files={"file": (path.name, path.read_bytes(), "application/octet-stream")})
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_upload_warns_when_wave_is_older_than_loaded(api, h):
    from test_invariants import WAVES

    first = _upload(api, h["c1"], WAVES[0])  # заезд 12.12
    assert first["warnings"] == []
    late = _upload(api, h["c1"], WAVES[2])  # заезд 20.12
    assert late["warnings"] == []
    out_of_order = _upload(api, h["c1"], WAVES[1])  # заезд 16.12 раньше 20.12 — загрузка проходит с предупреждением
    (w,) = out_of_order["warnings"]
    assert w["code"] == "WAVE_OUT_OF_ORDER" and "20.12.2026" in w["message"]
    assert w["params"] == {"loaded_check_in": "2026-12-20", "new_check_in": "2026-12-16"}
    assert out_of_order["run_id"] and out_of_order["arrivals"] > 0
