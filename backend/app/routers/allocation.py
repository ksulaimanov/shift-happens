"""Загрузка волны (Excel) и просмотр результата конкретного прогона
расселения.

Переиспользует allocation.py (чистые allocate()/_parse_wave_sheet) и
app/services/allocation_adapter.py (перенос результата в БД) — здесь только
HTTP-слой: разбор multipart-файла, проверки и сериализация ответа.
"""

from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import allocation as alloc
from app.config import get_demo_today
from app.db import get_db
from app.dependencies import require_role
from app.models import AllocationRun, Bed, Building, Employee, Notification, Room, Stay, User
from app.services.allocation_adapter import load_state_from_db, save_allocation_result

router = APIRouter(prefix="/api", tags=["allocation"])

# Коды Unplaced из allocation.py, при которых человеку вообще не досталось
# койки (в отличие от "female_floor_full_p4"/"overflow_p4"/"needs_approval_p1" —
# это информационные уведомления об уже СОСТОЯВШЕМСЯ временном размещении).
_UNPLACED_CODES = ("NO_BED_IN_CAMP", "female_floor_full")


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
    content = await file.read()

    try:
        wb = openpyxl.load_workbook(BytesIO(content), data_only=True)
    except Exception as exc:  # noqa: BLE001 — любая ошибка разбора файла = 400, не 500
        return JSONResponse(status_code=400, content={"errors": [f"Не удалось открыть файл как Excel: {exc}"]})

    errors: list[str] = []
    for sheet_name in ("Заезд", "Выезд"):
        if sheet_name not in wb.sheetnames:
            errors.append(f"В файле нет листа «{sheet_name}»")
    if errors:
        return JSONResponse(status_code=400, content={"errors": errors})

    state = load_state_from_db(db)

    def parse_sheet(name: str) -> list[alloc.Person]:
        ws = wb[name]
        header_found = any(row[0] == "№" for row in ws.iter_rows(values_only=True))
        if not header_found:
            errors.append(f"На листе «{name}» не найдена строка заголовка (ячейка «№»)")
            return []
        try:
            people = alloc._parse_wave_sheet(ws, state.employees)
        except Exception as exc:  # noqa: BLE001 — например, нечитаемая дата заезда/выезда
            errors.append(f"Лист «{name}»: не удалось разобрать данные — {exc}")
            return []
        if not people:
            errors.append(f"На листе «{name}» нет ни одной строки с таб. №")
        return people

    arrivals = parse_sheet("Заезд")
    departures = parse_sheet("Выезд")
    if errors:
        return JSONResponse(status_code=400, content={"errors": errors})

    assignments, unplaced, notifications = alloc.allocate(arrivals, departures, state)

    # Дата прогона — начало волны (самая ранняя дата заезда), иначе "сегодня"
    # демо-системы (например, волна состоит только из выездов).
    run_date = min((p.check_in for p in arrivals), default=get_demo_today())

    run = save_allocation_result(
        db, state, departures, assignments, notifications,
        wave_file=file.filename, run_date=run_date,
    )

    return {
        "run_id": run.id,
        "arrivals": len(arrivals),
        "departures": len(departures),
        "placed": len(assignments),
        "unplaced": len(unplaced),
    }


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

    effective_camp = _effective_camp(current_user, camp)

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
        })
        if stay.approval_status == "pending_commandant":
            pending += 1
        else:
            placed += 1

    # "Не хватило места" (Unplaced из allocate()) не хранится отдельной
    # таблицей — повторно используем Notification этого же прогона с кодами
    # unplaced-типа (вариант "б" из ТЗ: проще, чем вводить отдельную таблицу
    # Unplaced, и этого достаточно для отчёта). Notification не хранит camp,
    # поэтому фильтруем по camp через Employee.tabno, когда сотрудник уже
    # известен справочнику; для совсем новых сотрудников camp определить
    # негде — такие строки показываются независимо от фильтра (редкий
    # случай, явно принятое упрощение).
    notif_rows = (
        db.query(Notification)
        .filter(Notification.allocation_run_id == run_id, Notification.code.in_(_UNPLACED_CODES))
        .all()
    )
    unplaced = []
    for n in notif_rows:
        emp = db.query(Employee).filter(Employee.tabno == n.tabno).first()
        emp_camp = emp.camp if emp else None
        if effective_camp and emp_camp and emp_camp != effective_camp:
            continue
        unplaced.append({"tabno": n.tabno, "fio": n.fio, "code": n.code, "reason": n.message})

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
