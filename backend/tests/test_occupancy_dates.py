"""Заселённость согласована с базой на любую дату: выезд не стирает проживание, а заканчивает его
накануне даты выезда, поэтому цифры «сегодня» не падают после загрузки будущей волны, а на дату заезда
видны и новые жильцы, и ожидающие подтверждения."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import func

from app.models import Bed, Room, Stay
from test_invariants import DEMO, WAVES, _upload


def _occupancy(api, headers, day: date) -> dict:
    resp = api.get("/api/occupancy", headers=headers, params={"date": day.isoformat()})
    assert resp.status_code == 200, resp.text
    return resp.json()


def _totals(body: dict) -> dict:
    keys = ("total_beds", "occupied", "pending", "free")
    return {k: sum(b[k] for b in body["buildings"]) for k in keys}


def _stays_on(db, day: date) -> int:
    """Проживания на дату в рабочих комнатах: по одному на койку (BED_OVERLAP = 0)."""
    return (
        db.query(func.count(Stay.id))
        .join(Bed, Stay.bed_id == Bed.id).join(Room, Bed.room_id == Room.id)
        .filter(Room.status == "работает", Stay.check_in <= day, Stay.check_out >= day)
        .scalar()
    )


def test_today_does_not_drop_after_loading_a_future_wave(api, h):
    today = date(2026, 12, 10)
    before = _totals(_occupancy(api, h["mgr"], today))
    _upload(api, h["c1"], WAVES[0])
    assert _totals(_occupancy(api, h["mgr"], today)) == before


def test_departing_stay_ends_the_day_before_instead_of_disappearing(api, h, db):
    _upload(api, h["c1"], WAVES[0])  # 12.12: сотрудник 1004 выезжает
    stay = db.query(Stay).filter(Stay.tabno == "1004").one()
    assert stay.check_out == date(2026, 12, 11)


@pytest.mark.parametrize("day", [date(2026, 12, 10), date(2026, 12, 12), date(2026, 12, 21), date(2027, 1, 3)])
def test_occupancy_matches_database_on_any_date(api, h, db, day):
    _upload(api, h["c1"], DEMO)
    body = _occupancy(api, h["mgr"], day)
    totals = _totals(body)
    assert body["date"] == day.isoformat()
    assert totals["occupied"] + totals["pending"] == _stays_on(db, day)
    assert totals["free"] == totals["total_beds"] - totals["occupied"] - totals["pending"]


def test_arrivals_and_pending_are_visible_on_the_arrival_date(api, h):
    _upload(api, h["c1"], DEMO)
    on_arrival = _totals(_occupancy(api, h["c1"], date(2026, 12, 21)))
    assert on_arrival["pending"] == 4  # ремонт, два новых сотрудника, женщина при полном П3
    assert _totals(_occupancy(api, h["c1"], date(2026, 12, 10)))["pending"] == 0
