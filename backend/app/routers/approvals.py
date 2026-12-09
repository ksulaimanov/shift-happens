"""Подтверждение/отклонение комендантом размещений, ожидающих решения
(approval_status == "pending_commandant" в терминах allocation.py/orm.Stay).

HTTP-слой тонкий: вся логика подбора альтернативной койки после отказа
живёт в allocation.reassign_after_rejection(), сюда она попадает только
через app/services/allocation_adapter.reject_stay().
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_role
from app.models import Bed, Building, Room, Stay, User
from app.services.allocation_adapter import approve_stay, load_state_from_db, reject_stay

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
            "check_in": stay.check_in,
            "check_out": stay.check_out,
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
        return {
            "stay_id": new_stay.id,
            "bed_code": bed_code,
            "room_number": room_number,
            "corpus": corpus,
            "approval_status": new_stay.approval_status,
        }

    return {"unplaced": {"code": unplaced.code, "reason": unplaced.reason}}
