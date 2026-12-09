"""Собирает демо-список отдела кадров data/demo/Вахта_демо.xlsx.

Файл рассчитан на загрузку сразу после seed (без предыдущих волн). Окна
проживания выбраны под данные кейса:
  * 12.12–27.12 (реальная волна 12.12): все пары сменщиков ещё заняты текущими
    жильцами, поэтому в Л2 свободно только 13 мест, и бригада из 16 человек
    даёт «не хватило мест». Обычные заезды берутся из волны 12.12, сменщик
    выезжает в этом же файле.
  * 21.12–04.01: гостевые брони освобождают П4 (до 20.12 он занят целиком),
    поэтому ремонт, новые сотрудники и женщина при полном женском этаже П3
    получают временные места в П4. Женский этаж заполняют сотрудницы со своими
    койками плюс новые сотрудницы на койки без закрепления.
Сценарии проверяются прогоном allocate() на состоянии после seed.

Запуск из корня репозитория:  backend/.venv/bin/python scripts/make_demo_wave.py
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import openpyxl  # noqa: E402
from openpyxl.styles import Font, PatternFill  # noqa: E402

import allocation as A  # noqa: E402

SRC = ROOT / "data" / "source"
OUT = ROOT / "data" / "demo" / "Вахта_демо.xlsx"
WAVE_12 = SRC / "Списки_на_вахту_Excel" / "Вахта_2026-12-12.xlsx"
LATE_IN, LATE_OUT = date(2026, 12, 21), date(2027, 1, 4)
HEADER = ["№", "Таб. №", "ФИО", "Пол", "Подразделение", "Должность", "Смена", "Лагерь", "Дата заезда", "Дата выезда", "Примечание"]
WIDTHS = [5, 8, 30, 5, 22, 28, 10, 18, 12, 12, 30]
NEW_NOTE = "Новый сотрудник, место не закреплено"
REPAIR_TABNO = "1233"  # закреплённая койка П2-308-1 в комнате на ремонте (data/source/койко_места.csv)

MALE = ["Алымкулов Руслан", "Бекмуратов Талгат", "Джумабаев Аскар", "Ермеков Нурбек", "Жээнбеков Улан",
        "Исмаилов Тимур", "Каримов Бектур", "Лукманов Эмил", "Маматов Азамат", "Назаров Бакай",
        "Осмоналиев Дастан", "Полотов Мирлан", "Рысбеков Кубат", "Садыков Нурлан", "Токтогулов Эрлис",
        "Урматов Канат", "Фарходов Илим", "Чынгышев Адис", "Шамиев Арген", "Эркинов Сардар"]
# разные должности подряд: иначе второй в паре подселяется к первому как «новый сотрудник» (временно), а не на свободное место Л2
NIGHT_POSITIONS = ["Стажёр-горнорабочий", "Стажёр-бурильщик", "Стажёр-взрывник", "Стажёр-машинист"]
NIGHT_NAMES = ["Данияр", "Тилек", "Марат"]
FEMALE = ["Алиева Гульнара", "Бейшенова Айгерим", "Давлеталиева Нурзат", "Есенгулова Мээрим", "Жакыпова Айнура",
          "Исакова Бермет", "Кубатова Элиза", "Ларионова Асель"]
# у каждой новой сотрудницы своя должность, иначе следующая подселится к коллеге по должности вместо женского этажа
FEMALE_POSITIONS = ["Кастелянша", "Посудомойщица", "Уборщица помещений", "Оператор стиральных машин",
                    "Администратор общежития", "Учётчица склада", "Раздатчица пищи", "Дежурная по этажу"]


def new_person(tabno, fio, gender, dept, pos, shift, camp, check_in=LATE_IN, check_out=LATE_OUT) -> A.Person:
    return A.Person(tabno=tabno, fio=fio, gender=gender, department=dept, position=pos, shift=shift,
                    camp=camp, check_in=check_in, check_out=check_out, is_new=True)


def known_person(e: A.Employee) -> A.Person:
    return A.Person(tabno=e.tabno, fio=e.fio, gender=e.gender, department=e.department, position=e.position,
                    shift=e.shift, camp=e.camp, check_in=LATE_IN, check_out=LATE_OUT)


def build() -> tuple[list[A.Person], list[A.Person], dict[str, str]]:
    state = A.build_initial_state(SRC)
    emps = state.employees
    real_arr, real_dep = A.load_wave_excel(WAVE_12, emps)
    dep_by_tabno = {p.tabno: p for p in real_dep}
    notes: dict[str, str] = {}

    # --- 12.12: обычные заезды на свои койки (сменщик выезжает в этом же файле)
    def regular(p: A.Person) -> bool:
        return not p.is_new and emps[p.tabno].partner_tabno in dep_by_tabno
    pion = [p for p in real_arr if regular(p) and p.camp == A.CAMP_PIONEER and p.gender == "М"]
    l2700 = [p for p in real_arr if regular(p) and p.camp == A.CAMP_2700]
    regulars = pion[:9] + [p for p in l2700 if p.shift == "Дневная"][:2] + [p for p in l2700 if p.shift == "Ночная"][:1]
    departures = [dep_by_tabno[emps[p.tabno].partner_tabno] for p in regulars]

    # --- 21.12: ремонт (закреплённая койка в комнате на ремонте)
    repair = known_person(emps[REPAIR_TABNO])
    new_men = [
        new_person("3001", MALE[0], "М", "ЗИФ", "Аппаратчик", "Ночная", A.CAMP_PIONEER),
        new_person("3002", MALE[1], "М", "Транспорт", "Автослесарь", "Дневная", A.CAMP_PIONEER),
    ]
    late = [repair] + new_men
    for p in new_men:
        notes[p.tabno] = NEW_NOTE

    def run(extra: list[A.Person]):
        ass, unp, _ = A.allocate(regulars + late + extra, departures, state)
        return ass, unp

    # --- 21.12: женский этаж. Сотрудницы на свои свободные койки, затем новые на койки без закрепления,
    # последняя новая уходит в пустую комнату П4
    free_beds = [b for b in state.beds.values() if state.rooms[b.room_id].female_floor
                 and A._bed_available(state, b.bed_id, LATE_IN, LATE_OUT)]
    women: list[A.Person] = []
    for b in sorted(free_beds, key=lambda b: b.bed_id):
        if b.primary_tabno:
            lived = {s.tabno for s in state.stays_in(b.bed_id) if s.kind == "Сотрудник"}
            home = next(t for t in (b.primary_tabno, b.partner_tabno) if t not in lived)
            women.append(known_person(emps[home]))
    for i in range(len(FEMALE)):
        women.append(new_person(f"31{i:02d}", FEMALE[i], "Ж", "Хозслужба", FEMALE_POSITIONS[i], "Дневная", A.CAMP_PIONEER))
        notes[women[-1].tabno] = NEW_NOTE
        ass, _ = run(women)
        if any(a.tabno == women[-1].tabno and a.temp_reason == "female_floor_full" for a in ass):
            break
    else:
        raise AssertionError("женский этаж не заполнился: нужно больше имён в FEMALE")

    # --- 12.12: бригада ночной смены Л2 больше, чем свободных мест в Л2
    night: list[A.Person] = []
    for i in range(40):
        night.append(new_person(f"32{i:02d}", f"{MALE[2 + i % 18].split()[0]} {NIGHT_NAMES[i // 18]}", "М", "Рудник",
                                NIGHT_POSITIONS[i % 4], "Ночная", A.CAMP_2700,
                                check_in=date(2026, 12, 12), check_out=date(2026, 12, 27)))
        if len([u for u in run(women + night)[1] if u.tabno.startswith("32")]) >= 3:
            break
    else:
        raise AssertionError("нехватка мест в Л2 не достигнута")
    for p in night:
        notes[p.tabno] = NEW_NOTE

    arrivals = regulars + late + women + night
    ass, unp = run(women + night)

    # самопроверка сценариев
    kinds = Counter((a.assignment_type, a.temp_reason) for a in ass)
    assert kinds[("permanent", None)] >= 10, kinds
    for reason in ("repair", "new_employee", "female_floor_full"):
        assert kinds[("temporary", reason)] >= 1, (reason, kinds)
    assert unp and all(u.reason for u in unp), unp
    assert not {"1002"} & ({p.tabno for p in arrivals} | {p.tabno for p in departures})
    return arrivals, departures, notes


def write(arrivals, departures, notes) -> None:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, title, people in (
        ("Заезд", "Список работников на вахту: заезды 12.12.2026 и 21.12.2026", arrivals),
        ("Выезд", "Список работников, убывающих с вахты 12.12.2026", departures),
    ):
        ws = wb.create_sheet(name)
        ws.append([title])
        ws.append(["ОсОО «Альянс Алтын», отдел кадров"])
        ws.append([])
        ws.append(HEADER)
        for c in ws[4]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="00D9D9D9")
        for n, p in enumerate(people, 1):
            ws.append([n, p.tabno, p.fio, p.gender, p.department, p.position, p.shift, p.camp,
                       p.check_in.strftime("%d.%m.%Y"), p.check_out.strftime("%d.%m.%Y"),
                       notes.get(p.tabno) if name == "Заезд" else None])
        for col, w in zip("ABCDEFGHIJK", WIDTHS):
            ws.column_dimensions[col].width = w
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)


if __name__ == "__main__":
    arr, dep, notes = build()
    write(arr, dep, notes)
    print(f"{OUT.relative_to(ROOT)}: заезд {len(arr)}, выезд {len(dep)}")
