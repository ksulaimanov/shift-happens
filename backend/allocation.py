"""
Расселение вахтовиков по комнатам.

Центральная часть модуля — чистая функция allocate(): принимает списки
заездов/выездов и текущее состояние лагерей, возвращает решения по
расселению, список тех, кому не хватило места, и уведомления для
руководителя. Никакого HTTP, БД или файлового I/O внутри allocate() и её
помощников — только данные в памяти, поэтому результат всегда
детерминирован и легко покрывается тестами.

Жёсткие правила (свой лагерь; не смешивать смены в комнате; не занимать
койку на пересекающиеся даты; женщины — только женский этаж, мужчины — не
на женский этаж; комната на ремонте не используется; нехватка мест
показывается, а не угадывается) реализованы в _bed_eligible() и не
менялись при добавлении workflow подтверждения комендантом — только
добавлена одна дополнительная проверка (_room_opposite_gender_conflict),
которая этим же шести правилам не противоречит, а усиливает правило 4 для
новой ситуации: временно женской комнаты в резервном корпусе П4.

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
    temp_reason: str | None = None  # "repair" | "new_employee" | "overflow" | "female_floor_full"
    home_bed_id: str | None = None
    approval_status: str = "approved"  # "approved" | "pending_commandant" | "rejected"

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
    approval_status: str  # "approved" | "pending_commandant"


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
    # Лагерь человека из строки Excel (Person.camp) на момент создания
    # уведомления — не тот же самый источник, что Employee.camp, у новых
    # сотрудников которого нет. Нужен для фильтрации unplaced по лагерю
    # коменданта в app/routers/allocation.py без обращения к Employee (см.
    # ORM Notification.camp и docs/audit.md, проблема №7).
    camp: str | None = None


@dataclass
class ReturnPlan:
    tabno: str
    fio: str
    from_bed_id: str
    to_bed_id: str
    reason: str


def _approval_status_for(assignment_type: str) -> str:
    """Подтверждение комендантом (не руководителя — см. notifications ниже):
    всё, что не "permanent", сохраняется как ожидающее решения."""
    return "approved" if assignment_type == "permanent" else "pending_commandant"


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
# Жёсткие правила (не менялись; _room_opposite_gender_conflict — не замена
# _gender_ok, а дополнительная проверка для комнат П4, которые уже заняты
# женщиной по резерву из пункта "женский этаж П3 полон")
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


def _room_opposite_gender_conflict(work: State, room_id: str, gender: str, check_in: date, check_out: date) -> bool:
    """В комнате уже живёт человек другого пола на пересекающиеся даты.

    Для комнат с female_floor это и так покрыто _gender_ok. Нужна она для
    временно женских комнат П4 (резерв, когда женский этаж П3 полон) —
    там female_floor статически = False, но мужчину туда подселять нельзя,
    пока там живёт женщина."""
    opposite = "М" if gender == "Ж" else "Ж"
    for bed in work.beds_in_room(room_id):
        for stay in work.stays_in(bed.bed_id):
            if stay.gender == opposite and stay.overlaps(check_in, check_out):
                return True
    return False


def _bed_eligible(work: State, bed: Bed, room: Room, person: Person) -> bool:
    if not room.is_usable:
        return False
    if bed.camp != person.camp:
        return False
    if not _gender_ok(room, person.gender):
        return False
    if _room_opposite_gender_conflict(work, room.room_id, person.gender, person.check_in, person.check_out):
        return False
    if not _bed_available(work, bed.bed_id, person.check_in, person.check_out):
        return False
    if _room_shift_conflict(work, room.room_id, person.shift, person.check_in, person.check_out):
        return False
    return True


def _eligible_beds(work: State, person: Person, excluded_bed_ids: frozenset[str] = frozenset()) -> list[Bed]:
    candidates = []
    for bed in work.beds.values():
        if bed.bed_id in excluded_bed_ids:
            continue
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


def _find_colleague_room_bed(
    work: State, person: Person, category: str | None, excluded_bed_ids: frozenset[str] = frozenset(),
) -> Bed | None:
    """Для нового сотрудника: свободная койка в комнате той же смены, где уже
    живут люди того же подразделения и должности."""
    candidates = []
    for bed in _eligible_beds(work, person, excluded_bed_ids):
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


def _find_corpus_bed(
    work: State, person: Person, category: str | None, corpus: str,
    excluded_bed_ids: frozenset[str] = frozenset(),
) -> Bed | None:
    candidates = [b for b in _eligible_beds(work, person, excluded_bed_ids) if b.corpus == corpus]
    if not candidates:
        return None
    return _pick_best_bed(work, candidates, person, category)


def _search_2700(
    work: State, person: Person, category: str | None, excluded_bed_ids: frozenset[str] = frozenset(),
) -> Bed | None:
    own_building = "Л1" if person.shift == "Дневная" else "Л2"
    bed = _find_corpus_bed(work, person, category, own_building, excluded_bed_ids)
    if bed is not None:
        return bed
    if ALLOW_CROSS_BUILDING_2700:
        other_building = "Л2" if own_building == "Л1" else "Л1"
        return _find_corpus_bed(work, person, category, other_building, excluded_bed_ids)
    return None


def _find_p4_female_room_bed(
    work: State, person: Person, excluded_bed_ids: frozenset[str] = frozenset(),
) -> Bed | None:
    """Резерв для женщин, когда женский этаж П3 полон: сначала свободная
    койка в уже помеченной женской комнате П4 (туда уже заселили женщину по
    этому же резерву), иначе любая полностью пустая комната П4 — она
    становится женской на время проживания (см. _room_opposite_gender_conflict,
    которая не даст подселить туда мужчину, пока там живёт женщина)."""
    rooms = sorted(
        (r for r in work.rooms.values() if r.corpus == "П4" and r.camp == person.camp and r.is_usable),
        key=lambda r: r.room_id,
    )
    marked_candidate: Bed | None = None
    empty_candidate: Bed | None = None
    for room in rooms:
        beds = sorted(work.beds_in_room(room.room_id), key=lambda b: b.bed_id)
        if not beds:
            continue
        # правило 2: смены в одной комнате не смешиваем, в том числе во временно женской комнате П4
        if _room_shift_conflict(work, room.room_id, person.shift, person.check_in, person.check_out):
            continue
        free_beds = [
            b for b in beds
            if b.bed_id not in excluded_bed_ids and _bed_available(work, b.bed_id, person.check_in, person.check_out)
        ]
        if not free_beds:
            continue
        has_female_resident = _room_opposite_gender_conflict(
            work, room.room_id, "М", person.check_in, person.check_out,
        )
        if has_female_resident:
            if marked_candidate is None:
                marked_candidate = free_beds[0]
        elif len(free_beds) == len(beds) and empty_candidate is None:
            empty_candidate = free_beds[0]
    return marked_candidate or empty_candidate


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
# Подбор места без закреплённой/временно закреплённой койки
# ---------------------------------------------------------------------------


@dataclass
class _PlacementResult:
    bed: Bed | None
    assignment_type: str | None = None
    temp_reason: str | None = None
    home_bed_id: str | None = None
    reason: str = ""
    notification: Notification | None = None
    unplaced_code: str | None = None
    unplaced_reason: str | None = None


def _place_without_home(
    work: State, person: Person, category: str | None, excluded_bed_ids: frozenset[str] = frozenset(),
) -> _PlacementResult:
    """Подбор места для человека без пригодной закреплённой койки — общая
    логика и для allocate(), и для повторного подбора после отказа
    коменданта (reassign_after_rejection)."""

    if person.is_new:
        colleague_bed = _find_colleague_room_bed(work, person, category, excluded_bed_ids)
        if colleague_bed is not None:
            return _PlacementResult(
                bed=colleague_bed, assignment_type="temporary", temp_reason="new_employee",
                reason=_explain_choice(work, colleague_bed, person, category,
                                        "новый сотрудник, подселён к коллегам по подразделению и должности"),
            )

    if person.camp == CAMP_2700:
        bed = _search_2700(work, person, category, excluded_bed_ids)
        if bed is not None:
            return _PlacementResult(bed=bed, assignment_type="permanent",
                                     reason=_explain_choice(work, bed, person, category))
        return _PlacementResult(
            bed=None, unplaced_code="NO_BED_IN_CAMP", unplaced_reason=_shortage_reason(person),
            notification=Notification(
                role="manager", tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP", camp=person.camp,
                message=(
                    f"В Лагере 2700 нет свободных мест для {_SHIFT_GENITIVE.get(person.shift, person.shift)} "
                    f"смены: сотруднику {person.fio} (таб. № {person.tabno}) не нашлось койки."
                ),
            ),
        )

    if person.gender == "Ж":
        candidates = _eligible_beds(work, person, excluded_bed_ids)
        if candidates:
            bed = _pick_best_bed(work, candidates, person, category)
            return _PlacementResult(bed=bed, assignment_type="permanent",
                                     reason=_explain_choice(work, bed, person, category))
        p4_bed = _find_p4_female_room_bed(work, person, excluded_bed_ids)
        if p4_bed is not None:
            return _PlacementResult(
                bed=p4_bed, assignment_type="temporary", temp_reason="female_floor_full",
                reason=(
                    f"женский этаж П3 полон, временно комната {p4_bed.room_id} в П4 "
                    "(на время проживания помечена женской)"
                ),
                notification=Notification(
                    role="manager", tabno=person.tabno, fio=person.fio, code="female_floor_full_p4", camp=person.camp,
                    message=(
                        f"Женский этаж П3 полон: сотрудница {person.fio} (таб. № {person.tabno}) временно "
                        f"размещена в комнате {p4_bed.room_id} корпуса П4 — на время её проживания комната "
                        "закрыта для мужчин."
                    ),
                    bed_id=p4_bed.bed_id,
                ),
            )
        return _PlacementResult(
            bed=None, unplaced_code="female_floor_full",
            unplaced_reason="нет свободных мест на женском этаже П3 и пустых комнат в П4",
            notification=Notification(
                role="manager", tabno=person.tabno, fio=person.fio, code="female_floor_full", camp=person.camp,
                message=(
                    f"На женском этаже П3 и в резерве П4 не осталось мест: сотруднице {person.fio} "
                    f"(таб. № {person.tabno}) не нашлось койки."
                ),
            ),
        )

    if person.is_new:
        p4_bed = _find_corpus_bed(work, person, category, "П4", excluded_bed_ids)
        if p4_bed is not None:
            return _PlacementResult(
                bed=p4_bed, assignment_type="temporary", temp_reason="new_employee",
                reason=_explain_choice(work, p4_bed, person, category,
                                        "новый сотрудник, свободных коллегских комнат нет, временно в П4"),
            )
        return _PlacementResult(
            bed=None, unplaced_code="NO_BED_IN_CAMP",
            unplaced_reason="новый сотрудник: нет свободных мест ни у коллег, ни в резервном корпусе П4",
            notification=Notification(
                role="manager", tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP", camp=person.camp,
                message=(
                    f"Новому сотруднику {person.fio} (таб. № {person.tabno}, {person.department}) не нашлось "
                    "места ни у коллег, ни в резервном корпусе П4."
                ),
            ),
        )

    preferred = _preferred_corpus(person, category)

    own_bed = _find_corpus_bed(work, person, category, preferred, excluded_bed_ids) if preferred else None
    if own_bed is not None:
        return _PlacementResult(bed=own_bed, assignment_type="permanent",
                                 reason=_explain_choice(work, own_bed, person, category))

    p4_bed = _find_corpus_bed(work, person, category, "П4", excluded_bed_ids)
    if p4_bed is not None:
        return _PlacementResult(
            bed=p4_bed, assignment_type="temporary", temp_reason="overflow",
            reason=_explain_choice(
                work, p4_bed, person, category,
                f"в профильном корпусе {preferred or 'подразделения'} нет мест, временно в П4",
            ),
            notification=Notification(
                role="manager", tabno=person.tabno, fio=person.fio, code="overflow_p4", camp=person.camp,
                message=(
                    f"{person.fio} (таб. № {person.tabno}, {person.department}) временно размещён "
                    f"в резервном корпусе П4 — в корпусе {preferred or 'подразделения'} нет свободных мест. "
                    f"Предложенная койка: {p4_bed.bed_id}."
                ),
                bed_id=p4_bed.bed_id,
            ),
        )

    if preferred != "П1":
        p1_bed = _find_corpus_bed(work, person, category, "П1", excluded_bed_ids)
        if p1_bed is not None:
            return _PlacementResult(
                bed=p1_bed, assignment_type="needs_approval",
                reason=_explain_choice(
                    work, p1_bed, person, category,
                    f"свободных мест нет ни в корпусе {preferred or 'подразделения'}, ни в П4, предложен П1",
                ),
                notification=Notification(
                    role="manager", tabno=person.tabno, fio=person.fio, code="needs_approval_p1", camp=person.camp,
                    message=(
                        f"{person.fio} (таб. № {person.tabno}, {person.department}) направлен в резерв П1 "
                        f"(вне профиля подразделения) — свободных мест нет ни в корпусе "
                        f"{preferred or 'подразделения'}, ни в П4. Ожидает подтверждения коменданта."
                    ),
                    bed_id=p1_bed.bed_id,
                ),
            )

    return _PlacementResult(
        bed=None, unplaced_code="NO_BED_IN_CAMP",
        unplaced_reason=(
            f"свободных мест не осталось ни в корпусе {preferred or 'подразделения'}, ни в резерве (П4, П1)"
        ),
        notification=Notification(
            role="manager", tabno=person.tabno, fio=person.fio, code="NO_BED_IN_CAMP", camp=person.camp,
            message=(
                f"Свободных мест не осталось ни в корпусе {preferred or 'подразделения'}, ни в резерве "
                f"(П4, П1): сотруднику {person.fio} (таб. № {person.tabno}) не нашлось койки."
            ),
        ),
    )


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
        approval_status = _approval_status_for(assignment_type)
        stay = Stay(
            tabno=person.tabno, fio=person.fio, gender=person.gender,
            department=person.department, position=person.position, shift=person.shift,
            check_in=person.check_in, check_out=person.check_out,
            assignment_type=assignment_type, temp_reason=temp_reason, home_bed_id=home_bed_id,
            approval_status=approval_status,
        )
        work.occupancy.setdefault(bed.bed_id, []).append(stay)
        assignments.append(Assignment(
            tabno=person.tabno, fio=person.fio, gender=person.gender,
            department=person.department, position=person.position, shift=person.shift,
            bed_id=bed.bed_id, room_id=bed.room_id, corpus=bed.corpus, camp=bed.camp,
            check_in=person.check_in, check_out=person.check_out,
            assignment_type=assignment_type, temp_reason=temp_reason, home_bed_id=home_bed_id,
            reason=reason, approval_status=approval_status,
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

        employee_category = category
        result = _place_without_home(work, person, employee_category)

        if result.bed is not None:
            do_assign(person, result.bed, result.assignment_type, result.temp_reason,
                       result.home_bed_id, result.reason)
            if result.notification is not None:
                notifications.append(result.notification)
        else:
            unplaced.append(_build_unplaced(person, result.unplaced_code, result.unplaced_reason))
            if result.notification is not None:
                notifications.append(result.notification)

    return assignments, unplaced, notifications


def apply_assignments(state: State, departures: list[Person], assignments: list[Assignment]) -> None:
    """Переносит результат allocate() в постоянное состояние между волнами
    заездов. Сама allocate() этого не делает — остаётся чистой функцией.

    Новых сотрудников, размещённых временно, закрепляет за их койкой, чтобы
    в следующей волне они возвращались туда же, а не искали место заново."""

    for person in departures:
        for stays in state.occupancy.values():
            stays[:] = [s for s in stays if s.tabno != person.tabno]

    for a in assignments:
        stay = Stay(
            tabno=a.tabno, fio=a.fio, gender=a.gender, department=a.department,
            position=a.position, shift=a.shift, check_in=a.check_in, check_out=a.check_out,
            assignment_type=a.assignment_type, temp_reason=a.temp_reason, home_bed_id=a.home_bed_id,
            approval_status=a.approval_status,
        )
        state.occupancy.setdefault(a.bed_id, []).append(stay)
        if a.temp_reason == "new_employee":
            state.pinned_homes[a.tabno] = a.bed_id


def reassign_after_rejection(
    state: State, bed_id: str, tabno: str, previously_rejected_bed_ids: set[str] | None = None,
) -> tuple[Assignment | None, Unplaced | None, list[Notification]]:
    """Комендант отклонил предложенную койку: человек возвращается в очередь,
    система подбирает следующую подходящую койку, исключая уже отклонённые.

    В отличие от allocate(), меняет переданный state напрямую — это не
    планирование "что если", а фиксация решения коменданта."""

    stays = state.occupancy.get(bed_id, [])
    stay = next((s for s in stays if s.tabno == tabno), None)
    if stay is None:
        raise ValueError(f"нет записи о проживании {tabno} на койке {bed_id}")
    stays.remove(stay)

    excluded = frozenset({bed_id} | (previously_rejected_bed_ids or set()))

    employee = state.employees.get(tabno)
    category = employee.category if employee else None
    person = Person(
        tabno=stay.tabno, fio=stay.fio, gender=stay.gender, department=stay.department,
        position=stay.position, shift=stay.shift, camp=state.beds[bed_id].camp,
        check_in=stay.check_in, check_out=stay.check_out, is_new=tabno not in state.employees,
    )

    if stay.temp_reason == "repair" and stay.home_bed_id:
        p4_bed = _find_corpus_bed(state, person, category, "П4", excluded)
        if p4_bed is not None:
            result = _PlacementResult(
                bed=p4_bed, assignment_type="temporary", temp_reason="repair", home_bed_id=stay.home_bed_id,
                reason=f"комната на ремонте, альтернативная временная койка {p4_bed.bed_id} в П4",
            )
        else:
            result = _PlacementResult(
                bed=None, unplaced_code="NO_BED_IN_CAMP",
                unplaced_reason="комната на ремонте, в резервном корпусе П4 свободных мест больше нет",
            )
    else:
        result = _place_without_home(state, person, category, excluded)

    if result.bed is None:
        return None, _build_unplaced(person, result.unplaced_code, result.unplaced_reason), (
            [result.notification] if result.notification else []
        )

    approval_status = _approval_status_for(result.assignment_type)
    new_stay = Stay(
        tabno=person.tabno, fio=person.fio, gender=person.gender, department=person.department,
        position=person.position, shift=person.shift, check_in=person.check_in, check_out=person.check_out,
        assignment_type=result.assignment_type, temp_reason=result.temp_reason, home_bed_id=result.home_bed_id,
        approval_status=approval_status,
    )
    state.occupancy.setdefault(result.bed.bed_id, []).append(new_stay)

    assignment = Assignment(
        tabno=person.tabno, fio=person.fio, gender=person.gender, department=person.department,
        position=person.position, shift=person.shift, bed_id=result.bed.bed_id, room_id=result.bed.room_id,
        corpus=result.bed.corpus, camp=result.bed.camp, check_in=person.check_in, check_out=person.check_out,
        assignment_type=result.assignment_type, temp_reason=result.temp_reason, home_bed_id=result.home_bed_id,
        reason=result.reason, approval_status=approval_status,
    )
    return assignment, None, ([result.notification] if result.notification else [])


def plan_returns(state: State) -> list[ReturnPlan]:
    """Для людей, временно живущих в П4 из-за ремонта их комнаты (temp_reason
    "repair"), проверяет, не освободилась ли закреплённая койка, и если да —
    предлагает переезд обратно. Сама переезд не выполняет — см. execute_return."""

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


def execute_return(state: State, plan: ReturnPlan) -> Assignment:
    """Выполняет переезд, предложенный plan_returns. Физически человек
    переезжает сразу (чтобы койка в П4 не простаивала забронированной), но
    запись остаётся pending_commandant — переезд должен быть подтверждён,
    как и любое другое размещение не "по умолчанию"."""

    old_stays = state.occupancy.get(plan.from_bed_id, [])
    old_stay = next((s for s in old_stays if s.tabno == plan.tabno), None)
    if old_stay is None:
        raise ValueError(f"нет записи о проживании {plan.tabno} на койке {plan.from_bed_id}")
    old_stays.remove(old_stay)

    new_stay = Stay(
        tabno=old_stay.tabno, fio=old_stay.fio, gender=old_stay.gender, department=old_stay.department,
        position=old_stay.position, shift=old_stay.shift, check_in=old_stay.check_in, check_out=old_stay.check_out,
        assignment_type="permanent", temp_reason=None, home_bed_id=None,
        approval_status="pending_commandant",
    )
    state.occupancy.setdefault(plan.to_bed_id, []).append(new_stay)

    home_bed = state.beds[plan.to_bed_id]
    return Assignment(
        tabno=new_stay.tabno, fio=new_stay.fio, gender=new_stay.gender, department=new_stay.department,
        position=new_stay.position, shift=new_stay.shift, bed_id=plan.to_bed_id, room_id=home_bed.room_id,
        corpus=home_bed.corpus, camp=home_bed.camp, check_in=new_stay.check_in, check_out=new_stay.check_out,
        assignment_type="permanent", temp_reason=None, home_bed_id=None, reason=plan.reason,
        approval_status="pending_commandant",
    )


def active_occupancy_count(state: State, kind: str | None = "Сотрудник") -> int:
    """Сколько коек реально считаются занятыми в отчётах заселённости —
    заявки, ожидающие решения коменданта (approval_status="pending_commandant"),
    не входят в это число, хотя сама койка уже зарезервирована и не может
    быть предложена кому-то ещё (см. _bed_available)."""
    return sum(
        1
        for stays in state.occupancy.values()
        for s in stays
        if (kind is None or s.kind == kind) and s.approval_status != "pending_commandant"
    )


# ---------------------------------------------------------------------------
# Загрузка данных (CSV/Excel) — не используется внутри allocate()
# ---------------------------------------------------------------------------


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


_DATE_FORMATS = ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y")


def _parse_date(value) -> date:
    """ДД.ММ.ГГГГ (формат кейса) плюс ГГГГ-ММ-ДД и ДД/ММ/ГГГГ — так встречаются
    даты в списках, которые готовят в разных версиях Excel/локалях. Настоящая
    дата Excel (datetime/date) принимается как есть."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"не удалось распознать дату: {value!r}")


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


class WaveValidationError(Exception):
    """Построчные ошибки листа волны, собранные ВСЕ сразу (не только первая),
    каждая — с номером строки Excel. `.errors` — список текстов по-русски."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


# Пол/смена/лагерь из отдела кадров бывают в разном регистре, с пробелами и
# (для пола) латинской "M" вместо кириллической "М" — визуально одно и то же,
# но строгое сравнение в allocate() иначе молча ломается (женщина "ж" считается
# не женщиной, смена "дневная" — не дневной и т. п.). Нормализация — часть
# разбора листа, сами правила allocate() (_bed_eligible и соседи) не трогаем.
_GENDER_CANON = {"М": "М", "Ж": "Ж"}
_SHIFT_CANON = {"дневная": "Дневная", "ночная": "Ночная"}
_CAMP_CANON = {CAMP_PIONEER.casefold(): CAMP_PIONEER, CAMP_2700.casefold(): CAMP_2700}


def _cell(row, idx: int):
    """Безопасный доступ к ячейке: openpyxl отдаёт укороченный кортеж для
    "пустых" строк (например, если после них в файле больше нет данных) —
    row[idx] для несуществующего idx бросал бы IndexError и валил весь лист."""
    return row[idx] if idx < len(row) else None


def _normalize_gender(raw, row_no: int, errors: list[str]) -> str | None:
    if raw is None or not str(raw).strip():
        errors.append(f"строка {row_no}: не указан пол")
        return None
    normalized = str(raw).strip().upper().replace("M", "М")  # латинская M -> кириллическая М
    canon = _GENDER_CANON.get(normalized)
    if canon is None:
        errors.append(f"строка {row_no}: неизвестное значение пола «{raw}» (допустимо «М» или «Ж»)")
        return None
    return canon


def _normalize_shift(raw, row_no: int, errors: list[str]) -> str | None:
    if raw is None or not str(raw).strip():
        errors.append(f"строка {row_no}: не указана смена")
        return None
    canon = _SHIFT_CANON.get(str(raw).strip().casefold())
    if canon is None:
        errors.append(f"строка {row_no}: неизвестная смена «{raw}» (допустимо «Дневная» или «Ночная»)")
        return None
    return canon


def _normalize_camp(raw, row_no: int, errors: list[str]) -> str | None:
    if raw is None or not str(raw).strip():
        errors.append(f"строка {row_no}: не указан лагерь")
        return None
    canon = _CAMP_CANON.get(str(raw).strip().casefold())
    if canon is None:
        errors.append(
            f"строка {row_no}: неизвестный лагерь «{raw}» (допустимо «{CAMP_PIONEER}» или «{CAMP_2700}»)"
        )
        return None
    return canon


def _parse_row_date(raw, row_no: int, column: str, errors: list[str]) -> date | None:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        errors.append(f"строка {row_no}, колонка «{column}»: дата не указана")
        return None
    try:
        return _parse_date(raw)
    except (ValueError, TypeError):
        errors.append(f"строка {row_no}, колонка «{column}»: не удалось распознать дату «{raw}»")
        return None


def _parse_wave_sheet(ws, employees: dict[str, Employee]) -> list[Person]:
    people: list[Person] = []
    errors: list[str] = []
    header_seen = False
    for row_no, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row and _cell(row, 0) == "№":
            header_seen = True
            continue
        if not header_seen:
            continue

        tabno_raw = _cell(row, 1)
        fio_raw = _cell(row, 2)
        # Полностью пустая строка (разрыв в списке отдела кадров) — пропускаем
        # молча, это не ошибка. Таб. № пуст, но что-то другое заполнено —
        # это уже подозрительная строка, явная ошибка с номером строки.
        if tabno_raw is None:
            if fio_raw is None:
                continue
            errors.append(f"строка {row_no}: не указан таб. №")
            continue
        tabno = str(tabno_raw).strip()
        if not tabno:
            if fio_raw is None:
                continue
            errors.append(f"строка {row_no}: не указан таб. №")
            continue

        gender = _normalize_gender(_cell(row, 3), row_no, errors)
        shift = _normalize_shift(_cell(row, 6), row_no, errors)
        camp = _normalize_camp(_cell(row, 7), row_no, errors)
        check_in = _parse_row_date(_cell(row, 8), row_no, "Дата заезда", errors)
        check_out = _parse_row_date(_cell(row, 9), row_no, "Дата выезда", errors)
        if check_in is not None and check_out is not None and check_out < check_in:
            errors.append(
                f"строка {row_no}: дата выезда ({check_out.strftime('%d.%m.%Y')}) раньше даты заезда "
                f"({check_in.strftime('%d.%m.%Y')})"
            )

        if gender is None or shift is None or camp is None or check_in is None or check_out is None:
            continue

        people.append(
            Person(
                tabno=tabno,
                fio=fio_raw,
                gender=gender,
                department=_cell(row, 4),
                position=_cell(row, 5),
                shift=shift,
                camp=camp,
                check_in=check_in,
                check_out=check_out,
                is_new=tabno not in employees,
            )
        )

    if errors:
        raise WaveValidationError(errors)
    return people


def load_wave_excel(path: Path, employees: dict[str, Employee]) -> tuple[list[Person], list[Person]]:
    wb = openpyxl.load_workbook(path, data_only=True)
    arrivals = _parse_wave_sheet(wb["Заезд"], employees)
    departures = _parse_wave_sheet(wb["Выезд"], employees)
    return arrivals, departures
