"""/api/me и спорт: расписание, бронирование, инструкторский учёт.

Тонкий слой над app.services.sport — здесь только разбор роли/запроса и
упаковка ответа, бизнес-правила (вместимость, лагерь, дни недели) живут
в сервисе.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_demo_today
from app.db import get_db
from app.dependencies import get_current_user, require_role
from app.models import User
from app.services import sport as sport_service
from app.services.events import publish

router = APIRouter(prefix="/api", tags=["sport"])


# ---------------------------------------------------------------------------
# GET /api/me
# ---------------------------------------------------------------------------

class StayInfo(BaseModel):
    room_number: str
    bed_code: str
    corpus: str
    camp: str
    check_in: date
    check_out: date


class MeResponse(BaseModel):
    tabno: str
    fio: str
    role: str
    camp: str | None
    department: str | None = None
    position: str | None = None
    shift: str | None = None
    wave_group: str | None = None
    stay: StayInfo | None = None


@router.get("/me", response_model=MeResponse)
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeResponse:
    info = sport_service.get_me_info(db, user, get_demo_today())
    return MeResponse(**info)


# ---------------------------------------------------------------------------
# GET /api/sport/schedule
# ---------------------------------------------------------------------------

@router.get("/sport/schedule")
def get_schedule(
    camp: str | None = Query(default=None),
    user: User = Depends(require_role("worker", "instructor", "foreman", "commandant", "manager")),
    db: Session = Depends(get_db),
) -> dict:
    if user.camp is not None:
        if camp is not None and camp != user.camp:
            raise HTTPException(status_code=403, detail="Нельзя смотреть расписание другого лагеря")
        effective_camp = user.camp
    else:
        # manager не привязан к лагерю — camp обязателен в запросе.
        if not camp:
            raise HTTPException(status_code=400, detail="Параметр camp обязателен")
        effective_camp = camp

    schedule = sport_service.weekly_schedule(db, effective_camp, get_demo_today())
    return {"camp": effective_camp, "schedule": schedule}


# ---------------------------------------------------------------------------
# POST /api/sport/bookings, DELETE /api/sport/bookings/{id}, GET /api/me/bookings
# ---------------------------------------------------------------------------

class BookingCreate(BaseModel):
    session_id: int
    date: date


class BookingResponse(BaseModel):
    id: int
    session_id: int
    employee_id: int
    booking_date: date
    status: str
    facility_name: str
    start_time: str
    end_time: str


@router.post("/sport/bookings", response_model=BookingResponse, status_code=201)
def create_booking(
    payload: BookingCreate,
    user: User = Depends(require_role("worker")),
    db: Session = Depends(get_db),
) -> BookingResponse:
    booking = sport_service.create_booking(db, user, payload.session_id, payload.date)
    session_obj = booking.session
    publish("booking_changed", user.camp, {"booking_id": booking.id, "session_id": booking.session_id, "status": booking.status})
    return BookingResponse(
        id=booking.id,
        session_id=booking.session_id,
        employee_id=booking.employee_id,
        booking_date=booking.booking_date,
        status=booking.status,
        facility_name=session_obj.facility.name,
        start_time=session_obj.start_time,
        end_time=session_obj.end_time,
    )


@router.delete("/sport/bookings/{booking_id}")
def delete_booking(
    booking_id: int,
    user: User = Depends(require_role("worker")),
    db: Session = Depends(get_db),
) -> dict:
    booking = sport_service.cancel_booking(db, user, booking_id)
    publish("booking_changed", user.camp, {"booking_id": booking.id, "status": booking.status})
    return {"id": booking.id, "status": booking.status}


@router.get("/me/bookings")
def get_my_bookings(
    user: User = Depends(require_role("worker")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return sport_service.list_my_bookings(db, user)


# ---------------------------------------------------------------------------
# Инструктор: GET /api/sport/sessions, roster, attendance
# ---------------------------------------------------------------------------

@router.get("/sport/sessions")
def get_sessions_for_date(
    date: date = Query(...),
    user: User = Depends(require_role("instructor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return sport_service.sessions_for_instructor(db, user.camp, date)


@router.get("/sport/sessions/{session_id}/roster")
def get_roster(
    session_id: int,
    date: date = Query(...),
    user: User = Depends(require_role("instructor")),
    db: Session = Depends(get_db),
) -> list[dict]:
    return sport_service.roster_for_session(db, session_id, user.camp, date)


class AttendancePayload(BaseModel):
    date: date
    tabno: str
    attended: bool


@router.post("/sport/sessions/{session_id}/attendance")
def post_attendance(
    session_id: int,
    payload: AttendancePayload,
    user: User = Depends(require_role("instructor")),
    db: Session = Depends(get_db),
) -> dict:
    booking = sport_service.set_attendance(db, session_id, user.camp, payload.date, payload.tabno, payload.attended)
    publish("attendance_marked", user.camp, {"booking_id": booking.id, "tabno": payload.tabno, "attended": booking.attended})
    return {"booking_id": booking.id, "attended": booking.attended}
