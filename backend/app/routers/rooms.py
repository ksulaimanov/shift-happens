"""Статус комнаты (работает / на ремонте) без заявки. Контракт — docs/api-new.md."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_role
from app.errors import ApiError
from app.models import Building, Room, User
from app.services.repair import put_room_on_repair, return_room

router = APIRouter(prefix="/api", tags=["rooms"])


class RoomStatus(BaseModel):
    status: str


@router.patch("/rooms/{room_number}/status")
def patch_room_status(
    room_number: str,
    body: RoomStatus,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("commandant")),
) -> dict:
    room = db.query(Room).filter(Room.room_number == room_number).first()
    if room is None:
        raise ApiError(404, "NOT_FOUND", "Комната не найдена")
    camp = db.get(Building, room.building_id).camp
    if current_user.camp and camp != current_user.camp:
        raise ApiError(403, "FOREIGN_CAMP", "Комната относится к другому лагерю")
    if body.status not in ("работает", "на ремонте"):
        raise ApiError(422, "BAD_STATUS", "Статус комнаты: «работает» или «на ремонте»")

    moved, unplaced, returns = [], [], []
    if body.status == "на ремонте":
        if room.status == "на ремонте":
            raise ApiError(409, "ROOM_ALREADY_ON_REPAIR", "Комната уже на ремонте")
        result = put_room_on_repair(db, room, camp, request_id=None)
        moved, unplaced = result["moved"], result["unplaced"]
    else:
        returns = return_room(db, room)
    db.commit()
    return {"room_number": room.room_number, "room_status": room.status, "moved": moved, "unplaced": unplaced, "returns": returns}
