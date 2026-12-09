from datetime import date

import pytest

from allocation import Bed, Employee, Person, Room, State, Stay, allocate

CAMP_P = "Пионерский лагерь"
CAMP_L = "Лагерь 2700"

IN, OUT = date(2026, 12, 12), date(2026, 12, 27)


def room(room_id, corpus="П1", camp=CAMP_P, female_floor=False, status="работает", capacity=1):
    return Room(room_id=room_id, corpus=corpus, camp=camp, floor=1, capacity=capacity,
                female_floor=female_floor, status=status)


def bed(bed_id, room_id, corpus="П1", camp=CAMP_P, primary=None, partner=None):
    return Bed(bed_id=bed_id, room_id=room_id, corpus=corpus, camp=camp,
               primary_tabno=primary, partner_tabno=partner)


def person(tabno, fio="Тестов Тест", gender="М", department="ЗИФ", position="Рабочий",
           shift="Дневная", camp=CAMP_P, check_in=IN, check_out=OUT, is_new=False):
    return Person(tabno=tabno, fio=fio, gender=gender, department=department, position=position,
                  shift=shift, camp=camp, check_in=check_in, check_out=check_out, is_new=is_new)


def state(rooms, beds, employees=None, occupancy=None):
    return State(
        rooms={r.room_id: r for r in rooms},
        beds={b.bed_id: b for b in beds},
        employees=employees or {},
        occupancy=occupancy or {},
    )


def test_home_bed_used_when_available():
    s = state(
        rooms=[room("К1")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002")],
    )
    p = person("1001")

    assignments, unplaced = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "К1-1"
    assert "закреплённая" in assignments[0].reason


def test_rule_only_own_camp():
    s = state(
        rooms=[room("Л1-1", corpus="Л1", camp=CAMP_L)],
        beds=[bed("Л1-1-1", "Л1-1", corpus="Л1", camp=CAMP_L)],
    )
    p = person("2001", department="Рудник", shift="Дневная", camp=CAMP_P)

    assignments, unplaced = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].tabno == "2001"
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_no_mixed_shifts_in_same_room():
    occupied_bed = bed("К1-1", "К1")
    free_bed = bed("К1-2", "К1")
    s = state(
        rooms=[room("К1", capacity=2)],
        beds=[occupied_bed, free_bed],
        occupancy={
            "К1-1": [Stay(tabno="9001", fio="Ночной Сменщик", gender="М", department="ЗИФ",
                          shift="Ночная", check_in=IN, check_out=OUT)]
        },
    )
    day_shift_person = person("1010", shift="Дневная")

    assignments, unplaced = allocate([day_shift_person], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_bed_frees_up_after_departure_in_same_room():
    s = state(
        rooms=[room("К1", capacity=2)],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1")],
        occupancy={
            "К1-1": [Stay(tabno="9001", fio="Ночной Сменщик", gender="М", department="ЗИФ",
                          shift="Ночная", check_in=IN, check_out=OUT)]
        },
    )
    leaving = person("9001", shift="Ночная", check_in=date(2026, 11, 27), check_out=IN)
    arriving = person("1010", shift="Дневная")

    assignments, unplaced = allocate([arriving], [leaving], s)

    assert not unplaced
    assert assignments[0].tabno == "1010"


def test_rule_partner_not_yet_departed_blocks_home_bed():
    s = state(
        rooms=[room("К1")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002")],
        occupancy={
            "К1-1": [Stay(tabno="1002", fio="Сменщик Ещё Тут", gender="М", department="ЗИФ",
                          shift="Дневная", check_in=date(2026, 11, 27), check_out=date(2026, 12, 15))]
        },
    )
    p = person("1001", check_in=IN, check_out=OUT)

    assignments, unplaced = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].tabno == "1001"


def test_rule_partner_not_yet_departed_falls_back_to_other_bed():
    s = state(
        rooms=[room("К1"), room("К2")],
        beds=[
            bed("К1-1", "К1", primary="1001", partner="1002"),
            bed("К2-1", "К2"),
        ],
        occupancy={
            "К1-1": [Stay(tabno="1002", fio="Сменщик Ещё Тут", gender="М", department="ЗИФ",
                          shift="Дневная", check_in=date(2026, 11, 27), check_out=date(2026, 12, 15))]
        },
    )
    p = person("1001", check_in=IN, check_out=OUT)

    assignments, unplaced = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "К2-1"
    assert "закреплённая" not in assignments[0].reason


def test_rule_women_only_on_female_floor():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True), room("К1")],
        beds=[bed("П3-1-1", "П3-1", corpus="П3"), bed("К1-1", "К1")],
    )
    woman = person("3001", gender="Ж")

    assignments, unplaced = allocate([woman], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П3-1-1"


def test_rule_men_never_on_female_floor():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True)],
        beds=[bed("П3-1-1", "П3-1", corpus="П3")],
    )
    man = person("1010", gender="М")

    assignments, unplaced = allocate([man], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_women_unplaced_reason_mentions_female_floor():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1")])
    woman = person("3001", gender="Ж")

    _, unplaced = allocate([woman], [], s)

    assert unplaced[0].code == "NO_FEMALE_BED"
    assert "женском этаже П3" in unplaced[0].reason


def test_rule_room_under_repair_excluded():
    s = state(
        rooms=[room("К1", status="на ремонте")],
        beds=[bed("К1-1", "К1")],
    )
    p = person("1010")

    assignments, unplaced = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].tabno == "1010"


def test_rule_shortage_reason_text_matches_expected_format():
    s = state(rooms=[], beds=[])
    p = person("2020", department="Рудник", shift="Ночная", camp=CAMP_L)

    _, unplaced = allocate([p], [], s)

    assert unplaced[0].code == "NO_BED_IN_CAMP"
    assert unplaced[0].reason == "нет свободных мест для ночной смены в Лагере 2700"


def test_new_employee_goes_last_and_loses_the_only_bed():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1")])
    new_hire = person("2019", is_new=True)
    existing = person("1010", is_new=False)

    assignments, unplaced = allocate([new_hire, existing], [], s)

    assert len(assignments) == 1
    assert assignments[0].tabno == "1010"
    assert unplaced[0].tabno == "2019"


def test_soft_rule_prefers_department_corpus():
    s = state(
        rooms=[room("П2-1", corpus="П2"), room("П3-1", corpus="П3")],
        beds=[bed("П2-1-1", "П2-1", corpus="П2"), bed("П3-1-1", "П3-1", corpus="П3")],
    )
    p = person("2019", department="ЗИФ")

    assignments, _ = allocate([p], [], s)

    assert assignments[0].corpus == "П2"


def test_soft_rule_prefers_room_with_colleagues():
    s = state(
        rooms=[room("К1", capacity=2), room("К2")],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1"), bed("К2-1", "К2")],
        occupancy={
            "К1-1": [Stay(tabno="9001", fio="Коллега", gender="М", department="ЗИФ",
                          shift="Дневная", check_in=IN, check_out=OUT)]
        },
    )
    p = person("2019", department="ЗИФ", shift="Дневная")

    assignments, _ = allocate([p], [], s)

    assert assignments[0].room_id == "К1"


def test_determinism_same_input_same_output():
    s = state(
        rooms=[room("К1", capacity=2), room("К2")],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1"), bed("К2-1", "К2")],
    )
    people = [person("1010"), person("1020")]

    a1, u1 = allocate(list(people), [], s)
    a2, u2 = allocate(list(people), [], s)

    assert [(a.tabno, a.bed_id) for a in a1] == [(a.tabno, a.bed_id) for a in a2]
    assert u1 == u2


def test_allocate_does_not_mutate_input_state():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1")])

    allocate([person("1010")], [], s)

    assert s.occupancy == {}


@pytest.mark.slow
def test_full_simulation_runs_on_all_wave_files():
    from run_allocation import simulate_all_waves

    reports = simulate_all_waves()

    assert len(reports) == 16
    for r in reports:
        assert r.placed + len(r.unplaced) == r.arrivals
