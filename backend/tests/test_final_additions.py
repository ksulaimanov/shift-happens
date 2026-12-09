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
