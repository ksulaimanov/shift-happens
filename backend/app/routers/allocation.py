"""Загрузка волны (Excel) и просмотр результата конкретного прогона
расселения.

Переиспользует allocation.py (чистые allocate()/_parse_wave_sheet) и
app/services/allocation_adapter.py (перенос результата в БД) — здесь только
HTTP-слой: разбор multipart-файла, проверки и сериализация ответа.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

import allocation as alloc
from app.config import get_demo_today
from app.db import get_db
from app.dependencies import require_role
from app.models import AllocationRun, Bed, Building, Notification, Room, Stay, User, WorkerNotification
from app.services.allocation_adapter import load_state_from_db, save_allocation_result
from app.services.brigade import find_foreman
from app.services.events import publish
from app.services.reasons import assignment_reason, unplaced_reason

router = APIRouter(prefix="/api", tags=["allocation"])

# Коды Unplaced из allocation.py, при которых человеку вообще не досталось
# койки (в отличие от "female_floor_full_p4"/"overflow_p4"/"needs_approval_p1" —
# это информационные уведомления об уже СОСТОЯВШЕМСЯ временном размещении).
_UNPLACED_CODES = ("NO_BED_IN_CAMP", "female_floor_full")

# Колонки листов «Заезд»/«Выезд» (позиции 1..9; в нулевой колонке «№»): так их читает alloc._parse_wave_sheet
_REQUIRED_COLUMNS = ["Таб. №", "ФИО", "Пол", "Подразделение", "Должность", "Смена", "Лагерь", "Дата заезда", "Дата выезда"]


def _bad(message: str) -> JSONResponse:
    return JSONResponse(status_code=400, content={"errors": [message]})


def _effective_camp(user: User, requested_camp: str | None) -> str | None:
    """Комендант (user.camp не None) видит только свой лагерь — запрос с
    другим camp в query считается ошибкой доступа. Руководитель (camp=None)
    может необязательно сузить выборку через query; без camp видит оба
    лагеря. Тот же помощник продублирован в approvals.py/occupancy.py —
    общего модуля вне зоны правок роутеров нет, а логика в три строки не
    стоит отдельного файла."""
    if user.camp is not None:
        if requested_camp and requested_camp != user.camp:
            raise HTTPException(status_code=403, detail="Нет доступа к данным другого лагеря")
        return user.camp
    return requested_camp


@router.post("/shifts/upload")
async def upload_shift_wave(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
):
    name = file.filename or ""
    if not name.lower().endswith((".xlsx", ".xlsm")):
        return _bad(f"Файл «{name or 'без имени'}» не подходит: нужен файл Excel в формате .xlsx. "
                    "Сохраните список в Excel как «Книга Excel (.xlsx)» и загрузите снова")
    content = await file.read()
    if not content:
        return _bad("Файл пустой. Выберите список отдела кадров в формате .xlsx")

    try:
        wb = openpyxl.load_workbook(BytesIO(content), data_only=True)
    except Exception:  # noqa: BLE001 — любая ошибка разбора файла = 400, не 500
        return _bad("Файл повреждён или не является книгой Excel. "
                    "Откройте его в Excel, сохраните как .xlsx и загрузите снова")

    errors: list[str] = []
    # Названия листов ищем без учёта регистра и пробелов по краям — отдел
    # кадров иногда сохраняет "заезд " или "ЗАЕЗД". actual_names хранит
    # настоящее имя листа в книге для канонического ярлыка "Заезд"/"Выезд".
    sheet_lookup = {s.strip().casefold(): s for s in wb.sheetnames}
    actual_names: dict[str, str] = {}
    for sheet_name in ("Заезд", "Выезд"):
        actual = sheet_lookup.get(sheet_name.casefold())
        if actual is None:
            errors.append(f"В файле нет листа «{sheet_name}». Найдены листы: "
                          + (", ".join(f"«{n}»" for n in wb.sheetnames) or "нет"))
        else:
            actual_names[sheet_name] = actual
    if errors:
        return JSONResponse(status_code=400, content={"errors": errors})

    state = load_state_from_db(db)

    def parse_sheet(name: str) -> list[alloc.Person]:
        ws = wb[actual_names[name]]
        header = next((row for row in ws.iter_rows(values_only=True) if row and row[0] == "№"), None)
        if header is None:
            errors.append(f"На листе «{name}» не найдена строка заголовка: в первой колонке должна быть ячейка «№»")
            return []
        titles = [str(c).strip() if c is not None else "" for c in header]
        missing = [c for c in _REQUIRED_COLUMNS if c not in titles]
        if missing:
            errors.append(f"На листе «{name}» нет колонок: " + ", ".join(f"«{c}»" for c in missing))
            return []
        if titles[1:10] != _REQUIRED_COLUMNS:
            errors.append(f"На листе «{name}» колонки идут в другом порядке. Нужен порядок: № | "
                          + " | ".join(_REQUIRED_COLUMNS))
            return []
        try:
            people = alloc._parse_wave_sheet(ws, state.employees)
        except alloc.WaveValidationError as e:
            # Все построчные ошибки листа сразу, не только первая.
            errors.extend(f"Лист «{name}», {msg}" for msg in e.errors)
            return []
        except Exception:  # noqa: BLE001 — неожиданная ошибка разбора (битый файл и т. п.)
            errors.append(f"Лист «{name}»: не удалось прочитать строки списка. Проверьте, что даты записаны "
                          "как ДД.ММ.ГГГГ и во всех строках заполнены колонки до «Дата выезда»")
            return []
        if not people:
            errors.append(f"На листе «{name}» нет ни одной строки с таб. №")
            return people

        # Дубль таб. № ВНУТРИ одного листа — это одна и та же строка отдела
        # кадров, продублированная по ошибке (две Stay на разных койках для
        # одного человека сразу нарушили бы правило "один человек — одна
        # койка"). Один и тот же таб. № и в "Заезд", и в "Выезд" одной волны —
        # легальный сменщик, здесь не проверяется (проверяем каждый лист
        # отдельно).
        counts = Counter(p.tabno for p in people)
        duplicate_tabnos = sorted(tabno for tabno, count in counts.items() if count > 1)
        if duplicate_tabnos:
            for tabno in duplicate_tabnos:
                errors.append(
                    f"На листе «{name}» таб. № {tabno} встречается несколько раз — "
                    "у каждого сотрудника должна быть одна строка"
                )
            return []
        return people

    arrivals = parse_sheet("Заезд")
    departures = parse_sheet("Выезд")
    if errors:
        return JSONResponse(status_code=400, content={"errors": errors})

    # Дата прогона — начало волны (самая ранняя дата заезда), иначе "сегодня"
    # демо-системы (например, волна состоит только из выездов).
    run_date = min((p.check_in for p in arrivals), default=get_demo_today())

    # Защита от повторной загрузки той же волны (комендант забыл, что уже
    # загрузил, или тот же файл грузят второй раз на показе). Правильное
    # решение — контрольная сумма содержимого файла в отдельной колонке
    # AllocationRun (например AllocationRun.wave_checksum: str | None), но
    # orm.py вне зоны этой правки, а добавленного под эту задачу поля там
    # нет (в отличие от Notification.camp, который уже подготовлен). Поэтому
    # сознательно используем более слабую, но ничего не трогающую в чужом
    # файле проверку: совпадение имени файла И даты начала волны среди уже
    # сохранённых прогонов. Она не отличит два РАЗНЫХ файлов с одинаковым
    # именем волны — для демо/реальной работы коменданта этого достаточно
    # (имя файла волны включает дату и обычно не переиспользуется для другой
    # волны); если понадобится точный контроль по содержимому байтов файла,
    # нужно поле с контрольной суммой в AllocationRun.
    if file.filename:
        duplicate_run = (
            db.query(AllocationRun)
            .filter(AllocationRun.wave_file == file.filename, AllocationRun.run_date == run_date)
            .order_by(AllocationRun.id.desc())
            .first()
        )
        if duplicate_run is not None:
            return JSONResponse(status_code=409, content={"errors": [
                f"Этот список уже загружен {run_date.strftime('%d.%m.%Y')}, прогон № {duplicate_run.id}. "
                "Повторная загрузка того же списка не нужна."
            ]})

    # Волна старше уже загруженной: не ошибка (загрузка идёт), но расселение
    # считается от текущего состояния, и коменданту стоит об этом знать.
    warnings = []
    last_loaded = (
        db.query(func.max(AllocationRun.run_date)).filter(AllocationRun.wave_file.is_not(None)).scalar()
        if arrivals else None
    )
    if last_loaded is not None and run_date < last_loaded:
        warnings.append({
            "code": "WAVE_OUT_OF_ORDER",
            "message": (
                f"Волна с заездом {run_date.strftime('%d.%m.%Y')} загружена после волны с заездом "
                f"{last_loaded.strftime('%d.%m.%Y')}: списки лучше загружать по порядку дат. "
                "Загрузка выполнена, проверьте расселение."
            ),
            "params": {"loaded_check_in": last_loaded.isoformat(), "new_check_in": run_date.isoformat()},
        })

    assignments, unplaced, notifications = alloc.allocate(arrivals, departures, state)

    run = save_allocation_result(
        db, state, departures, assignments, notifications,
        wave_file=file.filename, run_date=run_date,
    )

    # Член чьей-то бригады не разместился вообще — уведомляем мастера
    # (department/shift/camp берём из строки Excel, а не из Stay — для
    # unplaced строки Stay не существует).
    arrivals_by_tabno = {p.tabno: p for p in arrivals}
    for u in unplaced:
        person = arrivals_by_tabno.get(u.tabno)
        if person is None:
            continue
        brigade_foreman = find_foreman(db, person.camp, person.department, person.shift)
        if brigade_foreman is None:
            continue
        db.add(WorkerNotification(
            tabno=brigade_foreman.tabno,
            kind="brigade_unplaced",
            text=f"Сотрудник вашей бригады не разместился: {u.fio} ({u.tabno}) — {u.reason}",
            payload=json.dumps({"tabno": u.tabno, "code": u.code, "reason": u.reason}),
        ))
    if unplaced:
        db.commit()

    camps = {p.camp for p in arrivals} | {p.camp for p in departures}
    for wave_camp in camps:
        publish("wave_uploaded", wave_camp, {"camp": wave_camp, "run_id": run.id})

    return {
        "run_id": run.id,
        "arrivals": len(arrivals),
        "departures": len(departures),
        "placed": len(assignments),
        "unplaced": len(unplaced),
        "warnings": warnings,
    }


@router.get("/allocation/latest")
def get_latest_allocation_run(
    camp: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
):
    """Последняя загрузка списка — чтобы коллега из другого лагеря или руководитель
    видели результат, не загружая файл заново (базовый прогон seed без файла не считается)."""
    run = db.query(AllocationRun).filter(AllocationRun.wave_file.is_not(None)).order_by(AllocationRun.id.desc()).first()
    if run is None:
        return None  # до первой загрузки — 200 и null, а не ошибка
    return _run_payload(db, run, _effective_camp(current_user, camp))


@router.get("/allocation/{run_id}")
def get_allocation_run(
    run_id: int,
    camp: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
):
    run = db.get(AllocationRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Прогон расселения не найден")
    return _run_payload(db, run, _effective_camp(current_user, camp))


def _run_payload(db: Session, run: AllocationRun, effective_camp: str | None) -> dict:
    run_id = run.id

    stay_rows = (
        db.query(Stay, Bed.bed_code, Room.room_number, Building.code, Building.camp)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(Stay.allocation_run_id == run_id)
    )
    if effective_camp:
        stay_rows = stay_rows.filter(Building.camp == effective_camp)

    stays = []
    placed = 0
    pending = 0
    for stay, bed_code, room_number, corpus, bld_camp in stay_rows.all():
        stays.append({
            "stay_id": stay.id,
            "tabno": stay.tabno,
            "fio": stay.fio,
            "bed_code": bed_code,
            "room_number": room_number,
            "corpus": corpus,
            "camp": bld_camp,
            "assignment_type": stay.placement_type,
            "temp_reason": stay.temp_reason,
            "approval_status": stay.approval_status,
            "reason": stay.reason,
            **assignment_reason(stay.reason),
        })
        if stay.approval_status == "pending_commandant":
            pending += 1
        else:
            placed += 1

    # "Не хватило места" (Unplaced из allocate()) не хранится отдельной
    # таблицей — повторно используем Notification этого же прогона с кодами
    # unplaced-типа (вариант "б" из ТЗ: проще, чем вводить отдельную таблицу
    # Unplaced, и этого достаточно для отчёта). Notification.camp — лагерь
    # из строки Excel (Person.camp), заполняется в allocation.py/
    # allocation_adapter.py при создании уведомления; фильтруем напрямую по
    # нему, а не через Employee.tabno — у новых сотрудников (самый частый
    # случай для unplaced) записи в Employee нет вообще, и прежний способ
    # пропускал их без фильтрации по лагерю (docs/audit.md, проблема №7).
    notif_rows = (
        db.query(Notification)
        .filter(Notification.allocation_run_id == run_id, Notification.code.in_(_UNPLACED_CODES))
        .all()
    )
    unplaced = []
    for n in notif_rows:
        if effective_camp and n.camp and n.camp != effective_camp:
            continue
        unplaced.append({"tabno": n.tabno, "fio": n.fio, "code": n.code, "reason": n.message, **unplaced_reason(n.message)})

    return {
        "run_id": run.id,
        "wave_file": run.wave_file,
        "run_date": run.run_date,
        "stays": stays,
        "unplaced": unplaced,
        "kpi": {
            "placed": placed,
            "pending": pending,
            "unplaced": len(unplaced),
        },
    }
