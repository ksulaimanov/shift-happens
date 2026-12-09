import sys
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import allocation as alloc
from app.db import Base, make_engine
from app.models import Bed, Employee, Room, Stay
from app.services.allocation_adapter import load_state_from_db
from seed import DATA_DIR, seed_database

WAVE_DIR = DATA_DIR / "Списки_на_вахту_Excel"
SNAPSHOT_DATE = date(2026, 12, 10)


@pytest.fixture(scope="module")
def db_session(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test.db"
    engine = make_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine)()
    seed_database(session, DATA_DIR)
    yield session
    session.close()


@pytest.mark.slow
def test_seed_counts_match_source_data(db_session):
    assert db_session.query(Room).count() == 250
    assert db_session.query(Bed).count() == 600
    assert db_session.query(Employee).count() == 1018

    active_now = (
        db_session.query(Stay)
        .filter(Stay.check_in <= SNAPSHOT_DATE, Stay.check_out >= SNAPSHOT_DATE)
        .count()
    )
    assert active_now == 511


@pytest.mark.slow
def test_seed_is_idempotent(db_session):
    before_rooms = db_session.query(Room).count()
    before_beds = db_session.query(Bed).count()
    before_stays = db_session.query(Stay).count()

    seed_database(db_session, DATA_DIR)

    assert db_session.query(Room).count() == before_rooms
    assert db_session.query(Bed).count() == before_beds
    assert db_session.query(Stay).count() == before_stays


@pytest.mark.slow
def test_allocate_via_adapter_matches_allocate_via_csv(db_session):
    csv_state = alloc.build_initial_state(DATA_DIR)
    wave_path = sorted(WAVE_DIR.glob("Вахта_*.xlsx"))[0]
    arrivals, departures = alloc.load_wave_excel(wave_path, csv_state.employees)

    csv_assignments, csv_unplaced, csv_notifications = alloc.allocate(arrivals, departures, csv_state)

    db_state = load_state_from_db(db_session)
    db_assignments, db_unplaced, db_notifications = alloc.allocate(arrivals, departures, db_state)

    def assignment_key(a: alloc.Assignment):
        return (a.tabno, a.bed_id, a.assignment_type, a.temp_reason, a.home_bed_id, a.reason)

    assert [assignment_key(a) for a in csv_assignments] == [assignment_key(a) for a in db_assignments]
    assert csv_unplaced == db_unplaced
    assert csv_notifications == db_notifications
    assert len(csv_assignments) + len(csv_unplaced) == len(arrivals)
