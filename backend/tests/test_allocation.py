from datetime import date

import pytest

from allocation import (
    Bed,
    Employee,
    Person,
    Room,
    State,
    Stay,
    active_occupancy_count,
    allocate,
    apply_assignments,
    execute_return,
    plan_returns,
    reassign_after_rejection,
)

CAMP_P = "Пионерский лагерь"
CAMP_L = "Лагерь 2700"

IN, OUT = date(2026, 12, 12), date(2026, 12, 27)


def room(room_id, corpus="П2", camp=CAMP_P, female_floor=False, status="работает", capacity=1):
    return Room(room_id=room_id, corpus=corpus, camp=camp, floor=1, capacity=capacity,
                female_floor=female_floor, status=status)


def bed(bed_id, room_id, corpus="П2", camp=CAMP_P, primary=None, partner=None):
    return Bed(bed_id=bed_id, room_id=room_id, corpus=corpus, camp=camp,
               primary_tabno=primary, partner_tabno=partner)


def person(tabno, fio="Тестов Тест", gender="М", department="ЗИФ", position="Рабочий",
           shift="Дневная", camp=CAMP_P, check_in=IN, check_out=OUT, is_new=False):
    return Person(tabno=tabno, fio=fio, gender=gender, department=department, position=position,
                  shift=shift, camp=camp, check_in=check_in, check_out=check_out, is_new=is_new)


def stay(tabno, fio="Коллега", gender="М", department="ЗИФ", position="Рабочий", shift="Дневная",
         check_in=IN, check_out=OUT, kind="Сотрудник", assignment_type="permanent",
         temp_reason=None, home_bed_id=None):
    return Stay(tabno=tabno, fio=fio, gender=gender, department=department, position=position,
                shift=shift, check_in=check_in, check_out=check_out, kind=kind,
                assignment_type=assignment_type, temp_reason=temp_reason, home_bed_id=home_bed_id)


def state(rooms, beds, employees=None, occupancy=None, pinned_homes=None):
    return State(
        rooms={r.room_id: r for r in rooms},
        beds={b.bed_id: b for b in beds},
        employees=employees or {},
        occupancy=occupancy or {},
        pinned_homes=pinned_homes or {},
    )


# ---------------------------------------------------------------------------
# Базовые правила (без изменений по смыслу)
# ---------------------------------------------------------------------------


def test_home_bed_used_when_available_is_permanent():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1", primary="1001", partner="1002")])
    p = person("1001")

    assignments, unplaced, notifications = allocate([p], [], s)

    assert not unplaced
    assert not notifications
    assert assignments[0].bed_id == "К1-1"
    assert assignments[0].assignment_type == "permanent"
    assert "закреплённая" in assignments[0].reason


def test_rule_only_own_camp():
    s = state(
        rooms=[room("Л1-1", corpus="Л1", camp=CAMP_L)],
        beds=[bed("Л1-1-1", "Л1-1", corpus="Л1", camp=CAMP_L)],
    )
    p = person("2001", department="Рудник", shift="Дневная", camp=CAMP_P)

    assignments, unplaced, _ = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].tabno == "2001"
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_no_mixed_shifts_in_same_room():
    s = state(
        rooms=[room("К1", capacity=2)],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1")],
        occupancy={"К1-1": [stay("9001", shift="Ночная")]},
    )
    day_shift_person = person("1010", shift="Дневная")

    assignments, unplaced, _ = allocate([day_shift_person], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_bed_frees_up_after_departure_in_same_room():
    s = state(
        rooms=[room("К1", capacity=2)],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1")],
        occupancy={"К1-1": [stay("9001", shift="Ночная")]},
    )
    leaving = person("9001", shift="Ночная", check_in=date(2026, 11, 27), check_out=IN)
    arriving = person("1010", shift="Дневная")

    assignments, unplaced, _ = allocate([arriving], [leaving], s)

    assert not unplaced
    assert assignments[0].tabno == "1010"
    assert assignments[0].assignment_type == "permanent"


def test_rule_partner_not_yet_departed_blocks_home_bed_falls_back_to_own_corpus():
    s = state(
        rooms=[room("К1"), room("К2")],
        beds=[
            bed("К1-1", "К1", primary="1001", partner="1002"),
            bed("К2-1", "К2"),
        ],
        occupancy={"К1-1": [stay("1002", check_in=date(2026, 11, 27), check_out=date(2026, 12, 15))]},
    )
    p = person("1001", check_in=IN, check_out=OUT)

    assignments, unplaced, _ = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "К2-1"
    assert assignments[0].assignment_type == "permanent"
    assert "закреплённая" not in assignments[0].reason


def test_rule_women_only_on_female_floor():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True), room("К1")],
        beds=[bed("П3-1-1", "П3-1", corpus="П3"), bed("К1-1", "К1")],
    )
    woman = person("3001", gender="Ж")

    assignments, unplaced, _ = allocate([woman], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П3-1-1"
    assert assignments[0].assignment_type == "permanent"


def test_rule_men_never_on_female_floor():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True)],
        beds=[bed("П3-1-1", "П3-1", corpus="П3")],
    )
    man = person("1010", gender="М")

    assignments, unplaced, _ = allocate([man], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_rule_room_under_repair_without_home_bed_excludes_room():
    s = state(rooms=[room("К1", status="на ремонте")], beds=[bed("К1-1", "К1")])
    p = person("1010")

    assignments, unplaced, _ = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].tabno == "1010"


def test_rule_shortage_reason_text_matches_expected_format():
    s = state(rooms=[], beds=[])
    p = person("2020", department="Рудник", shift="Ночная", camp=CAMP_L)

    _, unplaced, notifications = allocate([p], [], s)

    assert unplaced[0].code == "NO_BED_IN_CAMP"
    assert unplaced[0].reason == "нет свободных мест для ночной смены в Лагере 2700"
    assert notifications[0].role == "manager"


def test_determinism_same_input_same_output():
    s = state(
        rooms=[room("К1", capacity=2), room("К2")],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1"), bed("К2-1", "К2")],
    )
    people = [person("1010"), person("1020")]

    a1, u1, n1 = allocate(list(people), [], s)
    a2, u2, n2 = allocate(list(people), [], s)

    assert [(a.tabno, a.bed_id) for a in a1] == [(a.tabno, a.bed_id) for a in a2]
    assert u1 == u2
    assert n1 == n2


def test_allocate_does_not_mutate_input_state():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1")])

    allocate([person("1010")], [], s)

    assert s.occupancy == {}
    assert s.pinned_homes == {}


# ---------------------------------------------------------------------------
# 1-2. Типы размещения и резерв П4 -> П1 внутри Пионерского лагеря
# ---------------------------------------------------------------------------


def test_reserve_overflow_to_p4_when_own_corpus_full():
    s = state(
        rooms=[room("П2-1", corpus="П2", capacity=0), room("П4-1", corpus="П4")],
        beds=[bed("П4-1-1", "П4-1", corpus="П4")],
    )
    p = person("2019", department="ЗИФ")

    assignments, unplaced, notifications = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П4-1-1"
    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].temp_reason == "overflow"
    assert notifications[0].code == "overflow_p4"
    assert "П4" in notifications[0].message
    assert notifications[0].bed_id == "П4-1-1"


def test_reserve_needs_approval_in_p1_when_own_corpus_and_p4_full():
    s = state(
        rooms=[room("П1-1", corpus="П1")],
        beds=[bed("П1-1-1", "П1-1", corpus="П1")],
    )
    p = person("2019", department="ЗИФ")

    assignments, unplaced, notifications = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П1-1-1"
    assert assignments[0].assignment_type == "needs_approval"
    assert assignments[0].temp_reason is None
    assert assignments[0].approval_status == "pending_commandant"
    assert notifications[0].code == "needs_approval_p1"
    assert notifications[0].role == "manager"
    assert "коменданта" in notifications[0].message


def test_female_floor_never_used_as_reserve_for_men():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True)],
        beds=[bed("П3-1-1", "П3-1", corpus="П3")],
    )
    p = person("2019", department="ЗИФ", gender="М")

    assignments, unplaced, _ = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


def test_female_floor_full_unplaced_with_notification():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1")])
    woman = person("3001", gender="Ж")

    _, unplaced, notifications = allocate([woman], [], s)

    assert unplaced[0].code == "female_floor_full"
    assert "женском этаже П3" in unplaced[0].reason
    assert notifications[0].code == "female_floor_full"


def test_no_space_anywhere_in_pioneer_camp_is_unplaced_with_notification():
    s = state(rooms=[], beds=[])
    p = person("2019", department="ЗИФ")

    assignments, unplaced, notifications = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"
    assert notifications[0].role == "manager"


# ---------------------------------------------------------------------------
# 3. Брони гостей блокируют койки П4
# ---------------------------------------------------------------------------


def test_guest_booking_blocks_p4_bed():
    s = state(
        rooms=[room("П4-1", corpus="П4")],
        beds=[bed("П4-1-1", "П4-1", corpus="П4")],
        occupancy={"П4-1-1": [stay("Г-010", fio="Гость", gender="М", department=None,
                                    position=None, shift=None, kind="Гость",
                                    check_in=IN, check_out=OUT)]},
    )
    p = person("2019", department="ЗИФ")

    assignments, unplaced, _ = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"


# ---------------------------------------------------------------------------
# 4. Новый сотрудник: подселение к коллегам и закрепление койки
# ---------------------------------------------------------------------------


def test_new_employee_placed_with_colleagues_same_department_and_position():
    s = state(
        rooms=[room("К1", capacity=2)],
        beds=[bed("К1-1", "К1"), bed("К1-2", "К1")],
        occupancy={"К1-1": [stay("9001", department="ЗИФ", position="Машинист мельницы")]},
    )
    new_hire = person("2019", department="ЗИФ", position="Машинист мельницы", is_new=True)

    assignments, unplaced, _ = allocate([new_hire], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "К1-2"
    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].temp_reason == "new_employee"


def test_new_employee_falls_back_to_p4_without_colleagues():
    s = state(rooms=[room("П4-1", corpus="П4")], beds=[bed("П4-1-1", "П4-1", corpus="П4")])
    new_hire = person("2019", department="ЗИФ", position="Машинист мельницы", is_new=True)

    assignments, unplaced, _ = allocate([new_hire], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П4-1-1"
    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].temp_reason == "new_employee"


def test_new_employee_bed_is_pinned_and_reused_next_wave():
    s = state(rooms=[room("П4-1", corpus="П4")], beds=[bed("П4-1-1", "П4-1", corpus="П4")])
    new_hire = person("2019", department="ЗИФ", position="Машинист мельницы", is_new=True)

    assignments, _, _ = allocate([new_hire], [], s)
    apply_assignments(s, [], assignments)

    assert s.pinned_homes["2019"] == "П4-1-1"

    leave = person("2019", department="ЗИФ", position="Машинист мельницы",
                    check_in=date(2026, 12, 12), check_out=date(2026, 12, 27))
    apply_assignments(s, [leave], [])
    assert s.occupancy["П4-1-1"] == []

    returning = person("2019", department="ЗИФ", position="Машинист мельницы", is_new=True,
                        check_in=date(2026, 12, 27), check_out=date(2027, 1, 11))
    assignments2, unplaced2, _ = allocate([returning], [], s)

    assert not unplaced2
    assert assignments2[0].bed_id == "П4-1-1"
    assert assignments2[0].assignment_type == "temporary"
    assert assignments2[0].temp_reason == "new_employee"
    assert "ранее закреплённое" in assignments2[0].reason


# ---------------------------------------------------------------------------
# 5-6. Ремонт закреплённой комнаты -> П4 -> plan_returns
# ---------------------------------------------------------------------------


def test_home_room_under_repair_moves_to_p4_as_temporary():
    s = state(
        rooms=[room("К1", status="на ремонте"), room("П4-1", corpus="П4")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002"), bed("П4-1-1", "П4-1", corpus="П4")],
    )
    p = person("1001")

    assignments, unplaced, _ = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П4-1-1"
    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].temp_reason == "repair"
    assert assignments[0].home_bed_id == "К1-1"


def test_home_room_under_repair_and_p4_full_is_unplaced():
    s = state(
        rooms=[room("К1", status="на ремонте")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002")],
    )
    p = person("1001")

    assignments, unplaced, _ = allocate([p], [], s)

    assert not assignments
    assert "ремонте" in unplaced[0].reason


def test_plan_returns_suggests_move_back_once_room_repaired():
    s = state(
        rooms=[room("К1", status="на ремонте"), room("П4-1", corpus="П4")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002"), bed("П4-1-1", "П4-1", corpus="П4")],
    )
    p = person("1001")

    assignments, _, _ = allocate([p], [], s)
    apply_assignments(s, [], assignments)

    assert plan_returns(s) == []

    repaired_room = s.rooms["К1"]
    s.rooms["К1"] = Room(
        room_id=repaired_room.room_id, corpus=repaired_room.corpus, camp=repaired_room.camp,
        floor=repaired_room.floor, capacity=repaired_room.capacity,
        female_floor=repaired_room.female_floor, status="работает",
    )

    plans = plan_returns(s)

    assert len(plans) == 1
    assert plans[0].tabno == "1001"
    assert plans[0].from_bed_id == "П4-1-1"
    assert plans[0].to_bed_id == "К1-1"


# ---------------------------------------------------------------------------
# 7. Лагерь 2700: без резерва между Л1/Л2
# ---------------------------------------------------------------------------


def test_2700_no_cross_building_reserve_by_default():
    s = state(
        rooms=[room("Л2-1", corpus="Л2", camp=CAMP_L)],
        beds=[bed("Л2-1-1", "Л2-1", corpus="Л2", camp=CAMP_L)],
    )
    p = person("2020", department="Рудник", shift="Дневная", camp=CAMP_L)

    assignments, unplaced, notifications = allocate([p], [], s)

    assert not assignments
    assert unplaced[0].code == "NO_BED_IN_CAMP"
    assert unplaced[0].reason == "нет свободных мест для дневной смены в Лагере 2700"
    assert notifications[0].role == "manager"


def test_2700_cross_building_reserve_when_flag_enabled(monkeypatch):
    import allocation

    monkeypatch.setattr(allocation, "ALLOW_CROSS_BUILDING_2700", True)
    s = state(
        rooms=[room("Л2-1", corpus="Л2", camp=CAMP_L)],
        beds=[bed("Л2-1-1", "Л2-1", corpus="Л2", camp=CAMP_L)],
    )
    p = person("2020", department="Рудник", shift="Дневная", camp=CAMP_L)

    assignments, unplaced, _ = allocate([p], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "Л2-1-1"


# ---------------------------------------------------------------------------
# Подтверждение комендантом, отказ -> новое предложение, резерв П4 для
# женщин, возврат после ремонта требует подтверждения
# ---------------------------------------------------------------------------


def test_permanent_assignment_is_approved_immediately():
    s = state(rooms=[room("К1")], beds=[bed("К1-1", "К1", primary="1001", partner="1002")])

    assignments, _, _ = allocate([person("1001")], [], s)

    assert assignments[0].approval_status == "approved"


def test_temporary_assignment_is_pending_commandant():
    s = state(rooms=[room("П4-1", corpus="П4")], beds=[bed("П4-1-1", "П4-1", corpus="П4")])
    new_hire = person("2019", is_new=True)

    assignments, _, _ = allocate([new_hire], [], s)

    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].approval_status == "pending_commandant"


def test_pending_does_not_count_as_housed_but_reserves_bed():
    s = state(rooms=[room("П4-1", corpus="П4")], beds=[bed("П4-1-1", "П4-1", corpus="П4")])
    new_hire = person("2019", is_new=True)

    assignments, _, _ = allocate([new_hire], [], s)
    apply_assignments(s, [], assignments)

    assert active_occupancy_count(s) == 0

    second_hire = person("2020", is_new=True)
    assignments2, unplaced2, _ = allocate([second_hire], [], s)

    assert not assignments2
    assert unplaced2[0].tabno == "2020"


def test_rejection_triggers_new_proposal_excluding_rejected_bed():
    s = state(
        rooms=[room("П4-1", corpus="П4"), room("П4-2", corpus="П4")],
        beds=[bed("П4-1-1", "П4-1", corpus="П4"), bed("П4-2-1", "П4-2", corpus="П4")],
    )
    new_hire = person("2019", is_new=True)

    assignments, _, _ = allocate([new_hire], [], s)
    apply_assignments(s, [], assignments)
    rejected_bed_id = assignments[0].bed_id

    new_assignment, unplaced, _ = reassign_after_rejection(s, rejected_bed_id, "2019")

    assert unplaced is None
    assert new_assignment.bed_id != rejected_bed_id
    assert new_assignment.bed_id in ("П4-1-1", "П4-2-1")
    assert new_assignment.approval_status == "pending_commandant"
    assert s.occupancy[rejected_bed_id] == []
    assert any(st.tabno == "2019" for st in s.occupancy[new_assignment.bed_id])


def test_rejection_with_no_alternative_left_is_unplaced():
    s = state(rooms=[room("П4-1", corpus="П4")], beds=[bed("П4-1-1", "П4-1", corpus="П4")])
    new_hire = person("2019", is_new=True)

    assignments, _, _ = allocate([new_hire], [], s)
    apply_assignments(s, [], assignments)
    rejected_bed_id = assignments[0].bed_id

    new_assignment, unplaced, _ = reassign_after_rejection(s, rejected_bed_id, "2019")

    assert new_assignment is None
    assert unplaced.tabno == "2019"
    assert s.occupancy[rejected_bed_id] == []


def test_rejection_of_repair_placement_keeps_home_bed_reference():
    s = state(
        rooms=[room("К1", status="на ремонте"), room("П4-1", corpus="П4"), room("П4-2", corpus="П4")],
        beds=[
            bed("К1-1", "К1", primary="1001", partner="1002"),
            bed("П4-1-1", "П4-1", corpus="П4"),
            bed("П4-2-1", "П4-2", corpus="П4"),
        ],
    )
    assignments, _, _ = allocate([person("1001")], [], s)
    apply_assignments(s, [], assignments)
    first_bed_id = assignments[0].bed_id
    assert assignments[0].temp_reason == "repair"
    assert assignments[0].home_bed_id == "К1-1"

    new_assignment, unplaced, _ = reassign_after_rejection(s, first_bed_id, "1001")

    assert unplaced is None
    assert new_assignment.temp_reason == "repair"
    assert new_assignment.home_bed_id == "К1-1"
    assert new_assignment.bed_id != first_bed_id


def test_female_floor_full_overflows_to_empty_p4_room_and_blocks_men():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True), room("П4-1", corpus="П4", capacity=2)],
        beds=[
            bed("П3-1-1", "П3-1", corpus="П3"),
            bed("П4-1-1", "П4-1", corpus="П4"),
            bed("П4-1-2", "П4-1", corpus="П4"),
        ],
        occupancy={"П3-1-1": [stay("3000", gender="Ж")]},
    )
    woman = person("3001", gender="Ж")

    assignments, unplaced, notifications = allocate([woman], [], s)

    assert not unplaced
    assert assignments[0].bed_id == "П4-1-1"
    assert assignments[0].room_id == "П4-1"
    assert assignments[0].assignment_type == "temporary"
    assert assignments[0].temp_reason == "female_floor_full"
    assert assignments[0].approval_status == "pending_commandant"
    assert notifications[0].code == "female_floor_full_p4"
    apply_assignments(s, [], assignments)

    man = person("1010", gender="М")
    man_assignments, man_unplaced, _ = allocate([man], [], s)

    assert not man_assignments
    assert man_unplaced[0].tabno == "1010"
    assert "П4-1-2" not in [a.bed_id for a in man_assignments]


def test_female_floor_full_unplaced_when_no_empty_p4_room():
    s = state(
        rooms=[room("П3-1", corpus="П3", female_floor=True), room("П4-1", corpus="П4")],
        beds=[bed("П3-1-1", "П3-1", corpus="П3"), bed("П4-1-1", "П4-1", corpus="П4")],
        occupancy={
            "П3-1-1": [stay("3000", gender="Ж")],
            "П4-1-1": [stay("1010", gender="М")],
        },
    )
    woman = person("3001", gender="Ж")

    _, unplaced, notifications = allocate([woman], [], s)

    assert unplaced[0].code == "female_floor_full"
    assert "П4" in unplaced[0].reason
    assert notifications[0].code == "female_floor_full"


def test_return_after_repair_requires_confirmation():
    s = state(
        rooms=[room("К1", status="на ремонте"), room("П4-1", corpus="П4")],
        beds=[bed("К1-1", "К1", primary="1001", partner="1002"), bed("П4-1-1", "П4-1", corpus="П4")],
    )
    assignments, _, _ = allocate([person("1001")], [], s)
    apply_assignments(s, [], assignments)

    repaired = s.rooms["К1"]
    s.rooms["К1"] = Room(
        room_id=repaired.room_id, corpus=repaired.corpus, camp=repaired.camp,
        floor=repaired.floor, capacity=repaired.capacity, female_floor=repaired.female_floor,
        status="работает",
    )

    plans = plan_returns(s)
    assert len(plans) == 1

    returned = execute_return(s, plans[0])

    assert returned.bed_id == "К1-1"
    assert returned.assignment_type == "permanent"
    assert returned.approval_status == "pending_commandant"
    assert s.occupancy["П4-1-1"] == []
    assert any(st.tabno == "1001" and st.approval_status == "pending_commandant" for st in s.occupancy["К1-1"])
    assert active_occupancy_count(s) == 0
    assert plan_returns(s) == []


@pytest.mark.slow
def test_full_simulation_runs_on_all_wave_files():
    """Та же проверка, что раньше гоняла run_allocation.py по CSV напрямую.

    run_allocation.py теперь собирает state через БД-адаптер (с побочными
    эффектами на реальный файл БД), поэтому полный прогон по всем волнам
    проверяется отдельно, на изолированной тестовой БД — см.
    tests/test_seed_and_adapter.py::test_allocate_via_adapter_matches_allocate_via_csv
    и build_initial_state() здесь же, в allocation.py, без БД.
    """
    from pathlib import Path

    from allocation import apply_assignments, build_initial_state, load_wave_excel, plan_returns

    data_dir = Path(__file__).resolve().parent.parent.parent / "data" / "source"
    wave_dir = data_dir / "Списки_на_вахту_Excel"
    state = build_initial_state(data_dir)

    wave_files = sorted(wave_dir.glob("Вахта_*.xlsx"))
    assert len(wave_files) == 16

    for path in wave_files:
        arrivals, departures = load_wave_excel(path, state.employees)
        assignments, unplaced, _notifications = allocate(arrivals, departures, state)
        apply_assignments(state, departures, assignments)
        assert len(assignments) + len(unplaced) == len(arrivals)

    plan_returns(state)
