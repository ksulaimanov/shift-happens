"""Подтверждение/отклонение комендантом размещений, ожидающих решения
(approval_status == "pending_commandant" в терминах allocation.py/orm.Stay).

HTTP-слой тонкий: вся логика подбора альтернативной койки после отказа
живёт в allocation.reassign_after_rejection(), сюда она попадает только
через app/services/allocation_adapter.reject_stay().
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_role
from app.models import Bed, Building, Employee, Room, Stay, User, WorkerNotification
from app.services.allocation_adapter import approve_stay, load_state_from_db, reject_stay
from app.services.brigade import find_foreman
from app.services.events import publish
from app.services.reasons import assignment_reason, unplaced_reason

router = APIRouter(prefix="/api/approvals", tags=["approvals"])


def _effective_camp(user: User, requested_camp: str | None) -> str | None:
    """См. app/routers/allocation.py — тот же трёхстрочный помощник,
    продублированный, чтобы роутеры не зависели друг от друга."""
    if user.camp is not None:
        if requested_camp and requested_camp != user.camp:
            raise HTTPException(status_code=403, detail="Нет доступа к данным другого лагеря")
        return user.camp
    return requested_camp


def _stay_camp(db: Session, bed_id: int) -> str | None:
    row = (
        db.query(Building.camp)
        .join(Room, Room.building_id == Building.id)
        .join(Bed, Bed.room_id == Room.id)
        .filter(Bed.id == bed_id)
        .first()
    )
    return row[0] if row else None


def _ensure_commandant_owns_stay(db: Session, user: User, stay: Stay) -> None:
    """Комендант может подтверждать/отклонять только размещения в своём
    лагере — даже если бы он подобрал stay_id другого лагеря вручную."""
    if user.camp is None:
        return
    if _stay_camp(db, stay.bed_id) != user.camp:
        raise HTTPException(status_code=403, detail="Запись относится к другому лагерю")


def _bed_info(db: Session, bed_id: int | None) -> dict | None:
    if bed_id is None:
        return None
    row = (
        db.query(Bed.bed_code, Room.room_number, Room.status, Building.code)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(Bed.id == bed_id)
        .first()
    )
    if row is None:
        return None
    return {"bed_code": row[0], "room_number": row[1], "room_status": row[2], "corpus": row[3]}


def _home_bed_id(db: Session, stay: Stay) -> int | None:
    """Закреплённая койка: явная (переезд после ремонта) либо из справочника по таб. №."""
    if stay.home_bed_id:
        return stay.home_bed_id
    emp = db.query(Employee).filter(Employee.tabno == stay.tabno).first()
    if emp is None:
        return None
    bed = db.query(Bed).filter((Bed.primary_employee_id == emp.id) | (Bed.partner_employee_id == emp.id)).first()
    return bed.id if bed else None


def _previous_bed_id(db: Session, stay: Stay) -> int | None:
    """Прежняя койка: где человек жил на предыдущей вахте (последнее более раннее проживание)."""
    prev = (
        db.query(Stay)
        .filter(Stay.tabno == stay.tabno, Stay.id != stay.id, Stay.check_in < stay.check_in, Stay.kind == "Сотрудник")
        .order_by(Stay.check_in.desc())
        .first()
    )
    return prev.bed_id if prev else None


@router.get("")
def list_approvals(
    camp: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant", "manager")),
):
    effective_camp = _effective_camp(current_user, camp)

    query = (
        db.query(Stay, Bed.bed_code, Room.room_number, Building.code, Building.camp)
        .join(Bed, Stay.bed_id == Bed.id)
        .join(Room, Bed.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .filter(Stay.approval_status == "pending_commandant")
    )
    if effective_camp:
        query = query.filter(Building.camp == effective_camp)

    result = []
    for stay, bed_code, room_number, corpus, bld_camp in query.all():
        result.append({
            "stay_id": stay.id,
            "tabno": stay.tabno,
            "fio": stay.fio,
            "bed_code": bed_code,
            "room_number": room_number,
            "corpus": corpus,
            "camp": bld_camp,
            "assignment_type": stay.placement_type,
            "temp_reason": stay.temp_reason,
            "reason": stay.reason,
            **assignment_reason(stay.reason),
            "check_in": stay.check_in,
            "check_out": stay.check_out,
            # откуда: прежняя койка (если жил раньше); home_bed — закреплённая койка по справочнику
            "from_bed": _bed_info(db, _previous_bed_id(db, stay)),
            "home_bed": _bed_info(db, _home_bed_id(db, stay)),
        })
    return result


@router.post("/{stay_id}/approve")
def approve(
    stay_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant")),
):
    stay = db.get(Stay, stay_id)
    if stay is None:
        raise HTTPException(status_code=404, detail="Запись о проживании не найдена")
    _ensure_commandant_owns_stay(db, current_user, stay)

    updated = approve_stay(db, stay_id, approved_by=current_user.tabno)

    bed_info = _bed_info(db, updated.bed_id)
    bed_code = bed_info["bed_code"] if bed_info else "—"
    camp = _stay_camp(db, updated.bed_id)
    db.add(WorkerNotification(
        tabno=updated.tabno,
        kind="stay_approved",
        text=f"Комендант подтвердил ваше размещение: {bed_code}",
        payload=json.dumps({"stay_id": updated.id, "bed_code": bed_code}),
    ))
    brigade_foreman = find_foreman(db, camp, updated.department, updated.shift)
    if brigade_foreman is not None:
        db.add(WorkerNotification(
            tabno=brigade_foreman.tabno,
            kind="brigade_stay_approved",
            text=f"Комендант подтвердил размещение сотрудника бригады {updated.fio} ({updated.tabno}): {bed_code}",
            payload=json.dumps({"stay_id": updated.id, "tabno": updated.tabno, "bed_code": bed_code}),
        ))
    db.commit()
    publish("approval_decided", camp, {"stay_id": updated.id, "approval_status": updated.approval_status})

    return {"stay_id": updated.id, "approval_status": updated.approval_status}


@router.post("/{stay_id}/reject")
def reject(
    stay_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant")),
):
    stay = db.get(Stay, stay_id)
    if stay is None:
        raise HTTPException(status_code=404, detail="Запись о проживании не найдена")
    _ensure_commandant_owns_stay(db, current_user, stay)

    # Захватываем бригаду отклоняемого проживания ДО reject_stay() — он удаляет
    # исходную строку Stay, а для случая "совсем не нашлось места" новой взять негде.
    orig_department, orig_shift = stay.department, stay.shift
    orig_camp = _stay_camp(db, stay.bed_id)

    state = load_state_from_db(db)
    new_stay, unplaced = reject_stay(db, state, stay_id)

    if new_stay is not None:
        bed_code, room_number, corpus = (
            db.query(Bed.bed_code, Room.room_number, Building.code)
            .join(Room, Bed.room_id == Room.id)
            .join(Building, Room.building_id == Building.id)
            .filter(Bed.id == new_stay.bed_id)
            .first()
        )
        camp = _stay_camp(db, new_stay.bed_id)
        db.add(WorkerNotification(
            tabno=new_stay.tabno,
            kind="stay_rejected",
            text=f"Комендант отклонил прежнее размещение, предложена новая койка: {bed_code}",
            payload=json.dumps({"stay_id": new_stay.id, "bed_code": bed_code}),
        ))
        brigade_foreman = find_foreman(db, camp, new_stay.department, new_stay.shift)
        if brigade_foreman is not None:
            db.add(WorkerNotification(
                tabno=brigade_foreman.tabno,
                kind="brigade_stay_rejected",
                text=(
                    f"Комендант отклонил прежнее размещение сотрудника бригады {new_stay.fio} "
                    f"({new_stay.tabno}), предложена новая койка: {bed_code}"
                ),
                payload=json.dumps({"stay_id": new_stay.id, "tabno": new_stay.tabno, "bed_code": bed_code}),
            ))
        db.commit()
        publish("approval_decided", camp, {"stay_id": new_stay.id, "approval_status": new_stay.approval_status})
        return {
            "stay_id": new_stay.id,
            "bed_code": bed_code,
            "room_number": room_number,
            "corpus": corpus,
            "approval_status": new_stay.approval_status,
            "reason": new_stay.reason,
            **assignment_reason(new_stay.reason),
        }

    db.add(WorkerNotification(
        tabno=unplaced.tabno,
        kind="stay_rejected",
        text="Комендант отклонил ваше размещение — свободного места не нашлось, уточните у коменданта",
        payload=json.dumps({"code": unplaced.code, "reason": unplaced.reason}),
    ))
    brigade_foreman = find_foreman(db, orig_camp, orig_department, orig_shift)
    if brigade_foreman is not None:
        db.add(WorkerNotification(
            tabno=brigade_foreman.tabno,
            kind="brigade_stay_rejected",
            text=(
                f"Комендант отклонил размещение сотрудника бригады {unplaced.fio} ({unplaced.tabno}) — "
                "свободного места не нашлось"
            ),
            payload=json.dumps({"tabno": unplaced.tabno, "code": unplaced.code, "reason": unplaced.reason}),
        ))
    db.commit()
    publish("approval_decided", orig_camp, {"stay_id": stay_id, "approval_status": "rejected"})
    return {"unplaced": {"code": unplaced.code, "reason": unplaced.reason, **unplaced_reason(unplaced.reason)}}
