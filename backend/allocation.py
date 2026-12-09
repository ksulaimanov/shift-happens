"""
Расселение вахтовиков по комнатам.

Центральная часть модуля — чистая функция allocate(): принимает списки
заездов/выездов и текущее состояние лагерей, возвращает решения по
расселению и список тех, кому не хватило места. Никакого HTTP, БД или
файлового I/O внутри allocate() и её помощников — только данные в памяти,
поэтому результат всегда детерминирован и легко покрывается тестами.

Загрузка CSV/Excel в конце файла — это уже не "чистая" часть, она отдельно
собирает State и списки Person из файлов в data/source.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import openpyxl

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

    def is_home_for(self, tabno: str) -> bool:
        return tabno in (self.primary_tabno, self.partner_tabno)


@dataclass
class Stay:
    """Проживание (текущее или уже известное на будущее) на одной койке."""

    tabno: str
    fio: str
    gender: str | None
    department: str | None
    shift: str | None
    check_in: date
    check_out: date
    kind: str = "Сотрудник"  # "Сотрудник" | "Гость"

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
class State:
    rooms: dict[str, Room]
    beds: dict[str, Bed]
    employees: dict[str, Employee]
    occupancy: dict[str, list[Stay]] = field(default_factory=dict)

    def stays_in(self, bed_id: str) -> list[Stay]:
        return self.occupancy.get(bed_id, [])

    def beds_in_room(self, room_id: str) -> list[Bed]:
        return [b for b in self.beds.values() if b.room_id == room_id]

    def copy_for_allocation(self) -> "State":
        """Поверхностная копия с независимым occupancy — чтобы allocate()
        никогда не мутировал состояние, переданное вызывающим кодом."""
        return State(
            rooms=self.rooms,
            beds=self.beds,
            employees=self.employees,
            occupancy={bed_id: list(stays) for bed_id, stays in self.occupancy.items()},
        )


@dataclass
class Assignment:
    tabno: str
    fio: str
    gender: str
    department: str
    shift: str
    bed_id: str
    room_id: str
    corpus: str
    camp: str
    check_in: date
    check_out: date
    reason: str


@dataclass
class Unplaced:
    tabno: str
    fio: str
    code: str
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


def _explain_choice(work: State, bed: Bed, person: Person, category: str | None) -> str:
    bits = []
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


# ---------------------------------------------------------------------------
# Причины отказа (правило 6)
# ---------------------------------------------------------------------------

_CAMP_PREPOSITIONAL = {
    "Пионерский лагерь": "Пионерском лагере",
    "Лагерь 2700": "Лагере 2700",
}
_SHIFT_GENITIVE = {
    "Дневная": "дневной",
    "Ночная": "ночной",
}


def _build_unplaced(person: Person) -> Unplaced:
    camp_phrase = _CAMP_PREPOSITIONAL.get(person.camp, person.camp)
    if person.gender == "Ж":
        return Unplaced(
            tabno=person.tabno,
            fio=person.fio,
            code="NO_FEMALE_BED",
            reason="нет свободных мест на женском этаже П3",
        )
    shift_word = _SHIFT_GENITIVE.get(person.shift)
    if shift_word:
        reason = f"нет свободных мест для {shift_word} смены в {camp_phrase}"
    else:
        reason = f"нет свободных мест для смены «{person.shift}» в {camp_phrase}"
    return Unplaced(tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP", reason=reason)


# ---------------------------------------------------------------------------
# allocate()
# ---------------------------------------------------------------------------


def allocate(
    arrivals: list[Person],
    departures: list[Person],
    state: State,
) -> tuple[list[Assignment], list[Unplaced]]:
    """Сначала освобождает койки по выезду, затем селит заезд.

    Не изменяет переданный state — работает на его копии, поэтому
    при одинаковых входных данных всегда даёт одинаковый результат.
    """

    work = state.copy_for_allocation()

    for person in departures:
        for stays in work.occupancy.values():
            stays[:] = [s for s in stays if s.tabno != person.tabno]

    home_bed_by_tabno: dict[str, Bed] = {}
    for bed in work.beds.values():
        if bed.primary_tabno:
            home_bed_by_tabno[bed.primary_tabno] = bed
        if bed.partner_tabno:
            home_bed_by_tabno[bed.partner_tabno] = bed

    ordered = [p for p in arrivals if not p.is_new] + [p for p in arrivals if p.is_new]

    assignments: list[Assignment] = []
    unplaced: list[Unplaced] = []

    for person in ordered:
        employee = work.employees.get(person.tabno)
        category = employee.category if employee else None

        bed = None
        reason = None

        home_bed = home_bed_by_tabno.get(person.tabno)
        if home_bed is not None:
            room = work.rooms[home_bed.room_id]
            if _bed_eligible(work, home_bed, room, person):
                bed = home_bed
                reason = f"закреплённая койка {home_bed.bed_id}"

        if bed is None:
            candidates = _eligible_beds(work, person)
            if candidates:
                bed = _pick_best_bed(work, candidates, person, category)
                reason = _explain_choice(work, bed, person, category)

        if bed is None:
            unplaced.append(_build_unplaced(person))
            continue

        stay = Stay(
            tabno=person.tabno,
            fio=person.fio,
            gender=person.gender,
            department=person.department,
            shift=person.shift,
            check_in=person.check_in,
            check_out=person.check_out,
        )
        work.occupancy.setdefault(bed.bed_id, []).append(stay)

        assignments.append(
            Assignment(
                tabno=person.tabno,
                fio=person.fio,
                gender=person.gender,
                department=person.department,
                shift=person.shift,
                bed_id=bed.bed_id,
                room_id=bed.room_id,
                corpus=bed.corpus,
                camp=bed.camp,
                check_in=person.check_in,
                check_out=person.check_out,
                reason=reason,
            )
        )

    return assignments, unplaced


def apply_assignments(state: State, departures: list[Person], assignments: list[Assignment]) -> None:
    """Переносит результат allocate() в постоянное состояние между волнами
    заездов. Сама allocate() этого не делает — остаётся чистой функцией."""

    for person in departures:
        for stays in state.occupancy.values():
            stays[:] = [s for s in stays if s.tabno != person.tabno]

    for a in assignments:
        stay = Stay(
            tabno=a.tabno,
            fio=a.fio,
            gender=a.gender,
            department=a.department,
            shift=a.shift,
            check_in=a.check_in,
            check_out=a.check_out,
        )
        state.occupancy.setdefault(a.bed_id, []).append(stay)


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


def load_initial_occupancy(path: Path, employees: dict[str, Employee]) -> dict[str, list[Stay]]:
    occupancy: dict[str, list[Stay]] = {}
    for row in _read_csv(path):
        kind = row["Кто"]
        tabno = row["Таб. № / ID"]
        emp = employees.get(tabno)
        stay = Stay(
            tabno=tabno,
            fio=row["ФИО"],
            gender=emp.gender if emp else None,
            department=emp.department if emp else None,
            shift=emp.shift if emp else None,
            check_in=_parse_date(row["Заехал"]),
            check_out=_parse_date(row["Плановый выезд"]),
            kind=kind,
        )
        occupancy.setdefault(row["Койко-место"], []).append(stay)
    return occupancy


def build_initial_state(data_dir: Path) -> State:
    rooms = load_rooms(data_dir / "комнаты.csv")
    beds = load_beds(data_dir / "койко_места.csv")
    employees = load_employees(data_dir / "сотрудники.csv")
    occupancy = load_initial_occupancy(data_dir / "заселение_на_10.12.2026.csv", employees)
    return State(rooms=rooms, beds=beds, employees=employees, occupancy=occupancy)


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
