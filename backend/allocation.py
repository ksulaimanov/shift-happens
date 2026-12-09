"""
Расселение вахтовиков по комнатам.

Центральная часть модуля — чистая функция allocate(): принимает списки
заездов/выездов и текущее состояние лагерей, возвращает решения по
расселению, список тех, кому не хватило места, и уведомления для
руководителя. Никакого HTTP, БД или файлового I/O внутри allocate() и её
помощников — только данные в памяти, поэтому результат всегда
детерминирован и легко покрывается тестами.

Загрузка CSV/Excel в конце файла — это уже не "чистая" часть, она отдельно
собирает State и списки Person из файлов в data/source.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl

# Резерв между корпусами Л1/Л2 в Лагере 2700 пока не согласован с заказчиком.
ALLOW_CROSS_BUILDING_2700 = False

CAMP_PIONEER = "Пионерский лагерь"
CAMP_2700 = "Лагерь 2700"

# ---------------------------------------------------------------------------
# Данные
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Room:
    room_id: str
    corpus: str
    camp: str
    floor: int
    capacity: int
    female_floor: bool
    status: str  # "работает" | "на ремонте"

    @property
    def is_usable(self) -> bool:
        return self.status == "работает"


@dataclass(frozen=True)
class Bed:
    bed_id: str
    room_id: str
    corpus: str
    camp: str
    primary_tabno: str | None
    partner_tabno: str | None


@dataclass
class Stay:
    """Проживание (текущее или уже известное на будущее) на одной койке."""

    tabno: str
    fio: str
    gender: str | None
    department: str | None
    position: str | None
    shift: str | None
    check_in: date
    check_out: date
    kind: str = "Сотрудник"  # "Сотрудник" | "Гость"
    assignment_type: str = "permanent"  # "permanent" | "temporary" | "needs_approval"
    temp_reason: str | None = None  # "repair" | "new_employee" | "overflow"
    home_bed_id: str | None = None

    def overlaps(self, check_in: date, check_out: date) -> bool:
        return self.check_in <= check_out and check_in <= self.check_out


@dataclass(frozen=True)
class Employee:
    tabno: str
    fio: str
    gender: str
    department: str
    position: str
    category: str
    camp: str
    shift: str
    group: str
    partner_tabno: str | None


@dataclass
class Person:
    """Строка из листа "Заезд" или "Выезд" вахтового списка."""

    tabno: str
    fio: str
    gender: str
    department: str
    position: str
    shift: str
    camp: str
    check_in: date
    check_out: date
    is_new: bool = False


@dataclass
class GuestBooking:
    guest_id: str
    fio: str
    gender: str
    organization: str
    purpose: str
    check_in: date
    check_out: date


@dataclass
class State:
    rooms: dict[str, Room]
    beds: dict[str, Bed]
    employees: dict[str, Employee]
    occupancy: dict[str, list[Stay]] = field(default_factory=dict)
    pinned_homes: dict[str, str] = field(default_factory=dict)  # таб.№ -> bed_id

    def stays_in(self, bed_id: str) -> list[Stay]:
        return self.occupancy.get(bed_id, [])

    def beds_in_room(self, room_id: str) -> list[Bed]:
        return [b for b in self.beds.values() if b.room_id == room_id]

    def copy_for_allocation(self) -> "State":
        """Поверхностная копия с независимым occupancy/pinned_homes — чтобы
        allocate() никогда не мутировал состояние, переданное вызывающим."""
        return State(
            rooms=self.rooms,
            beds=self.beds,
            employees=self.employees,
            occupancy={bed_id: list(stays) for bed_id, stays in self.occupancy.items()},
            pinned_homes=dict(self.pinned_homes),
        )


@dataclass
class Assignment:
    tabno: str
    fio: str
    gender: str
    department: str
    position: str
    shift: str
    bed_id: str
    room_id: str
    corpus: str
    camp: str
    check_in: date
    check_out: date
    assignment_type: str  # "permanent" | "temporary" | "needs_approval"
    temp_reason: str | None
    home_bed_id: str | None
    reason: str


@dataclass
class Unplaced:
    tabno: str
    fio: str
    code: str
    reason: str


@dataclass
class Notification:
    role: str
    tabno: str
    fio: str
    code: str
    message: str
    bed_id: str | None = None


@dataclass
class ReturnPlan:
    tabno: str
    fio: str
    from_bed_id: str
    to_bed_id: str
    reason: str


# ---------------------------------------------------------------------------
# Мягкие правила: предпочтение по корпусу
# ---------------------------------------------------------------------------

_PRODUCTION_DEPARTMENTS = {"ЗИФ", "Энергетика и ГЭС", "Ремонтная служба"}
_SERVICE_DEPARTMENTS = {"Транспорт", "Хозслужба"}


def _preferred_corpus(person: Person, category: str | None) -> str | None:
    if person.department == "Рудник":
        return "Л1" if person.shift == "Дневная" else "Л2"
    if category == "ИТР":
        return "П1"
    if person.department in _PRODUCTION_DEPARTMENTS:
        return "П2"
    if person.department in _SERVICE_DEPARTMENTS:
        return "П3"
    return None


# ---------------------------------------------------------------------------
# Жёсткие правила
# ---------------------------------------------------------------------------


def _gender_ok(room: Room, gender: str) -> bool:
    return room.female_floor if gender == "Ж" else not room.female_floor


def _bed_available(work: State, bed_id: str, check_in: date, check_out: date) -> bool:
    return not any(s.overlaps(check_in, check_out) for s in work.stays_in(bed_id))


def _room_shift_conflict(work: State, room_id: str, shift: str, check_in: date, check_out: date) -> bool:
    for bed in work.beds_in_room(room_id):
        for stay in work.stays_in(bed.bed_id):
            if stay.kind != "Сотрудник":
                continue
            if stay.shift and stay.shift != shift and stay.overlaps(check_in, check_out):
                return True
    return False


def _bed_eligible(work: State, bed: Bed, room: Room, person: Person) -> bool:
    if not room.is_usable:
        return False
    if bed.camp != person.camp:
        return False
    if not _gender_ok(room, person.gender):
        return False
    if not _bed_available(work, bed.bed_id, person.check_in, person.check_out):
        return False
    if _room_shift_conflict(work, room.room_id, person.shift, person.check_in, person.check_out):
        return False
    return True


def _eligible_beds(work: State, person: Person) -> list[Bed]:
    candidates = []
    for bed in work.beds.values():
        room = work.rooms[bed.room_id]
        if _bed_eligible(work, bed, room, person):
            candidates.append(bed)
    candidates.sort(key=lambda b: b.bed_id)
    return candidates


# ---------------------------------------------------------------------------
# Мягкие правила: выбор лучшей свободной койки
# ---------------------------------------------------------------------------


def _room_colleagues(work: State, room_id: str, person: Person) -> tuple[bool, int]:
    """(есть ли коллега той же смены и подразделения, сколько мест занято)."""
    has_colleague = False
    filled = 0
    for bed in work.beds_in_room(room_id):
        for stay in work.stays_in(bed.bed_id):
            if not stay.overlaps(person.check_in, person.check_out):
                continue
            filled += 1
            if stay.kind == "Сотрудник" and stay.department == person.department and stay.shift == person.shift:
                has_colleague = True
    return has_colleague, filled


def _score_bed(work: State, bed: Bed, person: Person, category: str | None) -> tuple[int, int, int]:
    corpus_match = int(_preferred_corpus(person, category) == bed.corpus)
    has_colleague, filled = _room_colleagues(work, bed.room_id, person)
    return (corpus_match, int(has_colleague), filled)


def _pick_best_bed(work: State, candidates: list[Bed], person: Person, category: str | None) -> Bed:
    return max(candidates, key=lambda b: _score_bed(work, b, person, category))


def _explain_choice(work: State, bed: Bed, person: Person, category: str | None, prefix: str = "") -> str:
    bits = [prefix] if prefix else []
    if _preferred_corpus(person, category) == bed.corpus:
        bits.append(f"корпус {bed.corpus} соответствует подразделению «{person.department}»")
    has_colleague, filled = _room_colleagues(work, bed.room_id, person)
    if has_colleague:
        bits.append("в комнате уже живут коллеги того же подразделения и смены")
    if filled > 0:
        bits.append(f"комната не пустая (занято мест: {filled})")
    if not bits:
        bits.append("свободная койка, подходящая по лагерю, полу и смене")
    return "; ".join(bits)


def _find_colleague_room_bed(work: State, person: Person, category: str | None) -> Bed | None:
    """Для нового сотрудника: свободная койка в комнате той же смены, где уже
    живут люди того же подразделения и должности."""
    candidates = []
    for bed in _eligible_beds(work, person):
        for roommate_bed in work.beds_in_room(bed.room_id):
            for stay in work.stays_in(roommate_bed.bed_id):
                if (
                    stay.kind == "Сотрудник"
                    and stay.department == person.department
                    and stay.position == person.position
                    and stay.overlaps(person.check_in, person.check_out)
                ):
                    candidates.append(bed)
                    break
            else:
                continue
            break
    if not candidates:
        return None
    return _pick_best_bed(work, candidates, person, category)


def _find_corpus_bed(work: State, person: Person, category: str | None, corpus: str) -> Bed | None:
    candidates = [b for b in _eligible_beds(work, person) if b.corpus == corpus]
    if not candidates:
        return None
    return _pick_best_bed(work, candidates, person, category)


def _search_2700(work: State, person: Person, category: str | None) -> Bed | None:
    own_building = "Л1" if person.shift == "Дневная" else "Л2"
    bed = _find_corpus_bed(work, person, category, own_building)
    if bed is not None:
        return bed
    if ALLOW_CROSS_BUILDING_2700:
        other_building = "Л2" if own_building == "Л1" else "Л1"
        return _find_corpus_bed(work, person, category, other_building)
    return None


# ---------------------------------------------------------------------------
# Причины отказа и уведомления
# ---------------------------------------------------------------------------

_CAMP_PREPOSITIONAL = {
    CAMP_PIONEER: "Пионерском лагере",
    CAMP_2700: "Лагере 2700",
}
_SHIFT_GENITIVE = {
    "Дневная": "дневной",
    "Ночная": "ночной",
}


def _shortage_reason(person: Person) -> str:
    camp_phrase = _CAMP_PREPOSITIONAL.get(person.camp, person.camp)
    shift_word = _SHIFT_GENITIVE.get(person.shift)
    if shift_word:
        return f"нет свободных мест для {shift_word} смены в {camp_phrase}"
    return f"нет свободных мест для смены «{person.shift}» в {camp_phrase}"


def _build_unplaced(person: Person, code: str, reason: str | None = None) -> Unplaced:
    return Unplaced(tabno=person.tabno, fio=person.fio, code=code, reason=reason or _shortage_reason(person))


# ---------------------------------------------------------------------------
# allocate()
# ---------------------------------------------------------------------------


def allocate(
    arrivals: list[Person],
    departures: list[Person],
    state: State,
) -> tuple[list[Assignment], list[Unplaced], list[Notification]]:
    """Сначала освобождает койки по выезду, затем селит заезд.

    Не изменяет переданный state — работает на его копии, поэтому
    при одинаковых входных данных всегда даёт одинаковый результат.
    """

    work = state.copy_for_allocation()

    for person in departures:
        for stays in work.occupancy.values():
            stays[:] = [s for s in stays if s.tabno != person.tabno]

    static_home_by_tabno: dict[str, Bed] = {}
    for bed in work.beds.values():
        if bed.primary_tabno:
            static_home_by_tabno[bed.primary_tabno] = bed
        if bed.partner_tabno:
            static_home_by_tabno[bed.partner_tabno] = bed

    ordered = [p for p in arrivals if not p.is_new] + [p for p in arrivals if p.is_new]

    assignments: list[Assignment] = []
    unplaced: list[Unplaced] = []
    notifications: list[Notification] = []

    def do_assign(person: Person, bed: Bed, assignment_type: str, temp_reason: str | None,
                  home_bed_id: str | None, reason: str) -> None:
        stay = Stay(
            tabno=person.tabno, fio=person.fio, gender=person.gender,
            department=person.department, position=person.position, shift=person.shift,
            check_in=person.check_in, check_out=person.check_out,
            assignment_type=assignment_type, temp_reason=temp_reason, home_bed_id=home_bed_id,
        )
        work.occupancy.setdefault(bed.bed_id, []).append(stay)
        assignments.append(Assignment(
            tabno=person.tabno, fio=person.fio, gender=person.gender,
            department=person.department, position=person.position, shift=person.shift,
            bed_id=bed.bed_id, room_id=bed.room_id, corpus=bed.corpus, camp=bed.camp,
            check_in=person.check_in, check_out=person.check_out,
            assignment_type=assignment_type, temp_reason=temp_reason, home_bed_id=home_bed_id,
            reason=reason,
        ))

    for person in ordered:
        employee = work.employees.get(person.tabno)
        category = employee.category if employee else None

        static_home = static_home_by_tabno.get(person.tabno)
        pinned_bed_id = work.pinned_homes.get(person.tabno)
        pinned_home = work.beds.get(pinned_bed_id) if pinned_bed_id else None
        home_bed, home_origin = (static_home, "static") if static_home else (pinned_home, "pinned")

        placed = False

        if home_bed is not None:
            home_room = work.rooms[home_bed.room_id]
            if not home_room.is_usable:
                p4_bed = _find_corpus_bed(work, person, category, "П4")
                if p4_bed is not None:
                    do_assign(
                        person, p4_bed, "temporary", "repair", home_bed.bed_id,
                        f"комната {home_room.room_id} на ремонте, временно в П4 до возвращения на {home_bed.bed_id}",
                    )
                else:
                    unplaced.append(_build_unplaced(
                        person, "NO_BED_IN_CAMP",
                        f"комната {home_room.room_id} на ремонте, в резервном корпусе П4 свободных мест нет",
                    ))
                placed = True
            elif _bed_eligible(work, home_bed, home_room, person):
                if home_origin == "static":
                    do_assign(person, home_bed, "permanent", None, None,
                              f"закреплённая койка {home_bed.bed_id}")
                else:
                    do_assign(person, home_bed, "temporary", "new_employee", None,
                              f"ранее закреплённое временное место {home_bed.bed_id}")
                placed = True

        if placed:
            continue

        if home_bed is None and person.is_new:
            colleague_bed = _find_colleague_room_bed(work, person, category)
            if colleague_bed is not None:
                do_assign(
                    person, colleague_bed, "temporary", "new_employee", None,
                    _explain_choice(work, colleague_bed, person, category,
                                     "новый сотрудник, подселён к коллегам по подразделению и должности"),
                )
                continue

        if person.camp == CAMP_2700:
            bed = _search_2700(work, person, category)
            if bed is not None:
                do_assign(person, bed, "permanent", None, None,
                          _explain_choice(work, bed, person, category))
            else:
                reason = _shortage_reason(person)
                unplaced.append(_build_unplaced(person, "NO_BED_IN_CAMP", reason))
                notifications.append(Notification(
                    role="manager", tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP",
                    message=(
                        f"В Лагере 2700 нет свободных мест для {_SHIFT_GENITIVE.get(person.shift, person.shift)} "
                        f"смены: сотруднику {person.fio} (таб. № {person.tabno}) не нашлось койки."
                    ),
                ))
            continue

        # Пионерский лагерь, без закреплённого/временного дома
        if person.gender == "Ж":
            candidates = _eligible_beds(work, person)
            if candidates:
                bed = _pick_best_bed(work, candidates, person, category)
                do_assign(person, bed, "permanent", None, None,
                          _explain_choice(work, bed, person, category))
            else:
                unplaced.append(_build_unplaced(
                    person, "female_floor_full", "нет свободных мест на женском этаже П3",
                ))
                notifications.append(Notification(
                    role="manager", tabno=person.tabno, fio=person.fio, code="female_floor_full",
                    message=(
                        f"На женском этаже П3 не осталось свободных мест: сотруднице {person.fio} "
                        f"(таб. № {person.tabno}) не нашлось койки."
                    ),
                ))
            continue

        if person.is_new:
            # Новый сотрудник без коллег в комнате: временно в П4, без уведомления
            # руководителю — это обычный, ожидаемый сценарий (пункт 4), а не
            # сигнал о нехватке мест в профильном корпусе (пункт 2).
            p4_bed = _find_corpus_bed(work, person, category, "П4")
            if p4_bed is not None:
                do_assign(person, p4_bed, "temporary", "new_employee", None,
                          _explain_choice(work, p4_bed, person, category,
                                           "новый сотрудник, свободных коллегских комнат нет, временно в П4"))
            else:
                unplaced.append(_build_unplaced(
                    person, "NO_BED_IN_CAMP",
                    "новый сотрудник: нет свободных мест ни у коллег, ни в резервном корпусе П4",
                ))
            continue

        preferred = _preferred_corpus(person, category)

        own_bed = _find_corpus_bed(work, person, category, preferred) if preferred else None
        if own_bed is not None:
            do_assign(person, own_bed, "permanent", None, None,
                      _explain_choice(work, own_bed, person, category))
            continue

        p4_bed = _find_corpus_bed(work, person, category, "П4")
        if p4_bed is not None:
            do_assign(
                person, p4_bed, "temporary", "overflow", None,
                _explain_choice(
                    work, p4_bed, person, category,
                    f"в профильном корпусе {preferred or 'подразделения'} нет мест, временно в П4",
                ),
            )
            notifications.append(Notification(
                role="manager", tabno=person.tabno, fio=person.fio, code="overflow_p4",
                message=(
                    f"{person.fio} (таб. № {person.tabno}, {person.department}) временно размещён "
                    f"в резервном корпусе П4 — в корпусе {preferred or 'подразделения'} нет свободных мест. "
                    f"Предложенная койка: {p4_bed.bed_id}."
                ),
                bed_id=p4_bed.bed_id,
            ))
            continue

        if preferred != "П1":
            p1_bed = _find_corpus_bed(work, person, category, "П1")
            if p1_bed is not None:
                do_assign(
                    person, p1_bed, "needs_approval", None, None,
                    _explain_choice(
                        work, p1_bed, person, category,
                        f"свободных мест нет ни в корпусе {preferred or 'подразделения'}, ни в П4, предложен П1",
                    ),
                )
                notifications.append(Notification(
                    role="manager", tabno=person.tabno, fio=person.fio, code="needs_approval_p1",
                    message=(
                        f"Требуется решение руководителя: сотруднику {person.fio} (таб. № {person.tabno}, "
                        f"{person.department}) предложена койка {p1_bed.bed_id} в корпусе П1 — свободных мест "
                        f"нет ни в профильном корпусе, ни в резервном П4."
                    ),
                    bed_id=p1_bed.bed_id,
                ))
                continue

        reason = (
            f"свободных мест не осталось ни в корпусе {preferred or 'подразделения'}, ни в резерве "
            "(П4, П1)"
        )
        unplaced.append(_build_unplaced(person, "NO_BED_IN_CAMP", reason))
        notifications.append(Notification(
            role="manager", tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP",
            message=(
                f"Свободных мест не осталось ни в корпусе {preferred or 'подразделения'}, ни в резерве "
                f"(П4, П1): сотруднику {person.fio} (таб. № {person.tabno}) не нашлось койки."
            ),
        ))

    return assignments, unplaced, notifications


def apply_assignments(state: State, departures: list[Person], assignments: list[Assignment]) -> None:
    """Переносит результат allocate() в постоянное состояние между волнами
    заездов. Сама allocate() этого не делает — остаётся чистой функцией.

    Новых сотрудников, размещённых временно, закрепляет за их койкой, чтобы
    в следующей волне они возвращались туда же, а не искали место заново.
    """

    for person in departures:
        for stays in state.occupancy.values():
            stays[:] = [s for s in stays if s.tabno != person.tabno]

    for a in assignments:
        stay = Stay(
            tabno=a.tabno, fio=a.fio, gender=a.gender, department=a.department,
            position=a.position, shift=a.shift, check_in=a.check_in, check_out=a.check_out,
            assignment_type=a.assignment_type, temp_reason=a.temp_reason, home_bed_id=a.home_bed_id,
        )
        state.occupancy.setdefault(a.bed_id, []).append(stay)
        if a.temp_reason == "new_employee":
            state.pinned_homes[a.tabno] = a.bed_id


def plan_returns(state: State) -> list[ReturnPlan]:
    """Для людей, временно живущих в П4 из-за ремонта их комнаты (temp_reason
    "repair"), проверяет, не освободилась ли закреплённая койка, и если да —
    предлагает переезд обратно."""

    plans: list[ReturnPlan] = []
    for bed_id, stays in state.occupancy.items():
        for stay in stays:
            if stay.temp_reason != "repair" or not stay.home_bed_id:
                continue
            home_bed = state.beds.get(stay.home_bed_id)
            if home_bed is None:
                continue
            home_room = state.rooms[home_bed.room_id]
            if not home_room.is_usable:
                continue
            if not _bed_available(state, home_bed.bed_id, stay.check_in, stay.check_out):
                continue
            plans.append(ReturnPlan(
                tabno=stay.tabno, fio=stay.fio, from_bed_id=bed_id, to_bed_id=home_bed.bed_id,
                reason=(
                    f"Комната {home_room.room_id} снова в работе — можно вернуть {stay.fio} "
                    f"с {bed_id} на закреплённую койку {home_bed.bed_id}."
                ),
            ))
    return plans


# ---------------------------------------------------------------------------
# Загрузка данных (CSV/Excel) — не используется внутри allocate()
# ---------------------------------------------------------------------------


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def _parse_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value).strip(), "%d.%m.%Y").date()


def load_rooms(path: Path) -> dict[str, Room]:
    rooms = {}
    for row in _read_csv(path):
        room = Room(
            room_id=row["Комната"],
            corpus=row["Корпус"],
            camp=row["Лагерь"],
            floor=int(row["Этаж"]),
            capacity=int(row["Мест"]),
            female_floor=row["Женский этаж"] == "да",
            status=row["Статус"],
        )
        rooms[room.room_id] = room
    return rooms


def load_beds(path: Path) -> dict[str, Bed]:
    beds = {}
    for row in _read_csv(path):
        bed = Bed(
            bed_id=row["Койко-место"],
            room_id=row["Комната"],
            corpus=row["Корпус"],
            camp=row["Лагерь"],
            primary_tabno=row["Закреплено за (таб. №)"] or None,
            partner_tabno=row["Сменщик (таб. №)"] or None,
        )
        beds[bed.bed_id] = bed
    return beds


def load_employees(path: Path) -> dict[str, Employee]:
    employees = {}
    for row in _read_csv(path):
        emp = Employee(
            tabno=row["Таб. №"],
            fio=row["ФИО"],
            gender=row["Пол"],
            department=row["Подразделение"],
            position=row["Должность"],
            category=row["Категория"],
            camp=row["Лагерь"],
            shift=row["Смена"],
            group=row["Вахтовая группа"],
            partner_tabno=row["Сменщик (таб. №)"] or None,
        )
        employees[emp.tabno] = emp
    return employees


def load_initial_occupancy(path: Path, employees: dict[str, Employee]) -> tuple[dict[str, list[Stay]], set[str]]:
    occupancy: dict[str, list[Stay]] = {}
    seated_ids: set[str] = set()
    for row in _read_csv(path):
        kind = row["Кто"]
        tabno = row["Таб. № / ID"]
        emp = employees.get(tabno)
        stay = Stay(
            tabno=tabno,
            fio=row["ФИО"],
            gender=emp.gender if emp else None,
            department=emp.department if emp else None,
            position=emp.position if emp else None,
            shift=emp.shift if emp else None,
            check_in=_parse_date(row["Заехал"]),
            check_out=_parse_date(row["Плановый выезд"]),
            kind=kind,
        )
        occupancy.setdefault(row["Койко-место"], []).append(stay)
        if kind == "Гость":
            seated_ids.add(tabno)
    return occupancy, seated_ids


def load_guest_bookings(path: Path) -> list[GuestBooking]:
    bookings = []
    for row in _read_csv(path):
        bookings.append(GuestBooking(
            guest_id=row["ID"],
            fio=row["ФИО"],
            gender=row["Пол"],
            organization=row["Организация"],
            purpose=row["Цель"],
            check_in=_parse_date(row["Дата заезда"]),
            check_out=_parse_date(row["Дата выезда"]),
        ))
    return bookings


def seed_guest_bookings(state: State, bookings: list[GuestBooking], already_seated_ids: set[str]) -> None:
    """Размещает брони гостей (гости_брони.csv) на конкретные койки П4
    (женщин — на женском этаже П3), пропуская уже учтённые в заселении.
    Простая жадная упаковка: нет собственного алгоритма подбора — это
    статичные брони отдела кадров, а не вахтовики, которых селит allocate().
    """

    for booking in sorted(bookings, key=lambda b: (b.check_in, b.guest_id)):
        if booking.guest_id in already_seated_ids:
            continue
        female = booking.gender == "Ж"
        pool = sorted(
            (b for b in state.beds.values() if state.rooms[b.room_id].female_floor == female
             and (b.corpus == "П4" or (female and b.corpus == "П3"))),
            key=lambda b: b.bed_id,
        )
        for bed in pool:
            room = state.rooms[bed.room_id]
            if room.is_usable and _bed_available(state, bed.bed_id, booking.check_in, booking.check_out):
                state.occupancy.setdefault(bed.bed_id, []).append(Stay(
                    tabno=booking.guest_id, fio=booking.fio, gender=booking.gender,
                    department=None, position=None, shift=None,
                    check_in=booking.check_in, check_out=booking.check_out, kind="Гость",
                ))
                break


def build_initial_state(data_dir: Path) -> State:
    rooms = load_rooms(data_dir / "комнаты.csv")
    beds = load_beds(data_dir / "койко_места.csv")
    employees = load_employees(data_dir / "сотрудники.csv")
    occupancy, seated_guest_ids = load_initial_occupancy(data_dir / "заселение_на_10.12.2026.csv", employees)
    state = State(rooms=rooms, beds=beds, employees=employees, occupancy=occupancy)
    guest_bookings = load_guest_bookings(data_dir / "гости_брони.csv")
    seed_guest_bookings(state, guest_bookings, seated_guest_ids)
    return state


def _parse_wave_sheet(ws, employees: dict[str, Employee]) -> list[Person]:
    people = []
    header_seen = False
    for row in ws.iter_rows(values_only=True):
        if row[0] == "№":
            header_seen = True
            continue
        if not header_seen or row[1] is None:
            continue
        tabno = str(row[1]).strip()
        people.append(
            Person(
                tabno=tabno,
                fio=row[2],
                gender=row[3],
                department=row[4],
                position=row[5],
                shift=row[6],
                camp=row[7],
                check_in=_parse_date(row[8]),
                check_out=_parse_date(row[9]),
                is_new=tabno not in employees,
            )
        )
    return people


def load_wave_excel(path: Path, employees: dict[str, Employee]) -> tuple[list[Person], list[Person]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    arrivals = _parse_wave_sheet(wb["Заезд"], employees)
    departures = _parse_wave_sheet(wb["Выезд"], employees)
    return arrivals, departures
