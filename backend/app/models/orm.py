"""ORM-модели хранилища.

Это отдельный слой вокруг allocation.py: таблицы соответствуют доменным
сущностям пура-модуля (Room/Bed/Employee/Stay/...), но сам allocate() ничего
не знает про SQLAlchemy — конвертацию делает app/services/allocation_adapter.py.

Сознательно НЕ объявляем relationship() для неоднозначных/самоссылочных
связей (две ссылки Bed -> Employee, Employee -> Employee), чтобы не тащить
сложную конфигурацию SQLAlchemy туда, где она не нужна: адаптер и seed.py
резолвят такие связи явными словарями tabno/bed_code -> id.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Building(Base):
    __tablename__ = "buildings"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True)
    camp: Mapped[str] = mapped_column(String(32))

    rooms: Mapped[list["Room"]] = relationship(back_populates="building")


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_number: Mapped[str] = mapped_column(String(16), unique=True)
    building_id: Mapped[int] = mapped_column(ForeignKey("buildings.id"))
    floor: Mapped[int]
    capacity: Mapped[int]
    female_floor: Mapped[bool] = mapped_column(default=False)
    status: Mapped[str] = mapped_column(String(16), default="работает")
    # Заявка, по которой комнату поставили на ремонт (None — ремонт без заявки или комната работает).
    repair_request_id: Mapped[int | None] = mapped_column(ForeignKey("requests.id"), nullable=True)

    building: Mapped["Building"] = relationship(back_populates="rooms")
    beds: Mapped[list["Bed"]] = relationship(back_populates="room")


class Bed(Base):
    __tablename__ = "beds"

    id: Mapped[int] = mapped_column(primary_key=True)
    bed_code: Mapped[str] = mapped_column(String(24), unique=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"))
    primary_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    partner_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)

    room: Mapped["Room"] = relationship(back_populates="beds")


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabno: Mapped[str] = mapped_column(String(16), unique=True)
    fio: Mapped[str] = mapped_column(String(128))
    gender: Mapped[str] = mapped_column(String(4))
    department: Mapped[str] = mapped_column(String(64))
    position: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(16))
    camp: Mapped[str] = mapped_column(String(32))
    shift: Mapped[str] = mapped_column(String(16))
    wave_group: Mapped[str] = mapped_column(String(8))
    partner_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)


class Guest(Base):
    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(primary_key=True)
    guest_code: Mapped[str] = mapped_column(String(16), unique=True)
    fio: Mapped[str] = mapped_column(String(128))
    gender: Mapped[str] = mapped_column(String(4))
    organization: Mapped[str] = mapped_column(String(128))
    purpose: Mapped[str] = mapped_column(String(128))
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)


class AllocationRun(Base):
    __tablename__ = "allocation_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    wave_file: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="черновик")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class Stay(Base):
    __tablename__ = "stays"

    id: Mapped[int] = mapped_column(primary_key=True)
    bed_id: Mapped[int] = mapped_column(ForeignKey("beds.id"))
    tabno: Mapped[str] = mapped_column(String(16))
    fio: Mapped[str] = mapped_column(String(128))
    gender: Mapped[str | None] = mapped_column(String(4), nullable=True)
    department: Mapped[str | None] = mapped_column(String(64), nullable=True)
    position: Mapped[str | None] = mapped_column(String(64), nullable=True)
    shift: Mapped[str | None] = mapped_column(String(16), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), default="Сотрудник")  # "Сотрудник" | "Гость"
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)
    placement_type: Mapped[str] = mapped_column(String(16), default="permanent")
    temp_reason: Mapped[str | None] = mapped_column(String(16), nullable=True)
    home_bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id"), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)  # объяснение выбора из Assignment.reason
    # approved | pending_commandant | rejected — подтверждает комендант, не руководитель.
    approval_status: Mapped[str] = mapped_column(String(20), default="approved")
    approved_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # null — не отмечено (заезд ещё не наступил или мастер не отметил);
    # "arrived" | "not_arrived" — отметка мастера бригады в день заезда и позже.
    arrival_status: Mapped[str | None] = mapped_column(String(16), nullable=True)
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable=True)
    guest_id: Mapped[int | None] = mapped_column(ForeignKey("guests.id"), nullable=True)
    allocation_run_id: Mapped[int | None] = mapped_column(ForeignKey("allocation_runs.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class PinnedHome(Base):
    """Закреплённая койка для сотрудников без официальной записи в
    employees (новые сотрудники) — чтобы при возврате на вахту их селили на
    то же место, а не искали заново. См. allocation.State.pinned_homes."""

    __tablename__ = "pinned_homes"

    tabno: Mapped[str] = mapped_column(String(16), primary_key=True)
    bed_id: Mapped[int] = mapped_column(ForeignKey("beds.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(16))
    tabno: Mapped[str] = mapped_column(String(16))
    fio: Mapped[str] = mapped_column(String(128))
    code: Mapped[str] = mapped_column(String(32))
    message: Mapped[str] = mapped_column(Text)
    # Лагерь человека из строки Excel на момент создания уведомления — не
    # резолвится через Employee (у новых сотрудников там ничего нет), чтобы
    # фильтрация unplaced по camp в routers/allocation.py не текла между
    # лагерями. Заполняется в allocation_adapter.py/allocation.py.
    camp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    bed_id: Mapped[int | None] = mapped_column(ForeignKey("beds.id"), nullable=True)
    stay_id: Mapped[int | None] = mapped_column(ForeignKey("stays.id"), nullable=True)
    allocation_run_id: Mapped[int | None] = mapped_column(ForeignKey("allocation_runs.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="новое")  # новое | принято | отклонено
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class SportFacility(Base):
    __tablename__ = "sport_facilities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(32))
    camp: Mapped[str] = mapped_column(String(32))
    capacity_per_session: Mapped[int]
    instructor: Mapped[str] = mapped_column(String(64))

    sessions: Mapped[list["SportSession"]] = relationship(back_populates="facility")


class SportSession(Base):
    __tablename__ = "sport_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("sport_facilities.id"))
    weekday: Mapped[str] = mapped_column(String(4))
    start_time: Mapped[str] = mapped_column(String(8))
    end_time: Mapped[str] = mapped_column(String(8))
    session_type: Mapped[str] = mapped_column(String(32))  # "Свободное посещение" | "Секция"

    facility: Mapped["SportFacility"] = relationship(back_populates="sessions")
    bookings: Mapped[list["Booking"]] = relationship(back_populates="session")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sport_sessions.id"))
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    booking_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="записан")
    attended: Mapped[bool | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    session: Mapped["SportSession"] = relationship(back_populates="bookings")


class RequestTicket(Base):
    """Заявка на обслуживание комнаты (регламент): подаёт вахтовик,
    обрабатывает комендант своего лагеря. Контракт — docs/api-new.md."""

    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    camp: Mapped[str] = mapped_column(String(32))
    room: Mapped[str] = mapped_column(String(16))
    author_tabno: Mapped[str] = mapped_column(String(16))
    author_fio: Mapped[str] = mapped_column(String(128))
    category: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    urgency: Mapped[str] = mapped_column(String(16), default="normal")  # normal | urgent
    status: Mapped[str] = mapped_column(String(16), default="new")  # new | in_progress | done | rejected
    assignee: Mapped[str | None] = mapped_column(String(128), nullable=True)
    commandant_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Если заявку подал мастер за сотрудника бригады — его таб. №; при самостоятельной
    # подаче вахтовиком остаётся None (author_tabno = filed_by_tabno по смыслу).
    filed_by_tabno: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )


class RequestStatusEvent(Base):
    """История смен статуса заявки — одна строка на каждый переход."""

    __tablename__ = "request_status_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id"))
    status: Mapped[str] = mapped_column(String(16))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class WorkerNotification(Base):
    """Уведомления вахтовику (подтверждение/отклонение размещения, смена
    статуса заявки, отмена записи на занятие) — отдельно от Notification
    (та таблица для коменданта/руководителя по расселению)."""

    __tablename__ = "worker_notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabno: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    payload: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON-строка
    is_read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class User(Base):
    """Один сервер на оба лагеря: у commandant/instructor/worker есть camp
    (запросы фильтруются по нему), у manager camp=None — видит оба лагеря."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tabno: Mapped[str] = mapped_column(String(16), unique=True)
    pin_hash: Mapped[str] = mapped_column(String(64))
    role: Mapped[str] = mapped_column(String(16))  # worker | commandant | foreman | instructor | manager
    fio: Mapped[str] = mapped_column(String(128))
    camp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Только у foreman: подразделение и смена определяют его бригаду —
    # сотрудники того же camp+department+shift. У остальных ролей не используется.
    department: Mapped[str | None] = mapped_column(String(64), nullable=True)
    shift: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
