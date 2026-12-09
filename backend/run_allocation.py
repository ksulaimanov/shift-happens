"""Прогон allocate() по всем волнам вахтовых списков и сводка результатов.

Состояние собирается из БД (через app.services.allocation_adapter), а не
читается из CSV напрямую — так тот же код обслуживает и API, и этот скрипт.
Исходные CSV в БД попадают один раз через seed.py; если база пуста, сидируем
её автоматически.

Запуск: python backend/run_allocation.py
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from allocation import Assignment, Notification, Unplaced, allocate, load_wave_excel, plan_returns
from app.db import Base, SessionLocal, engine
from app.models import Room
from app.services.allocation_adapter import load_state_from_db, save_allocation_result
from seed import seed_database

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "source"
WAVE_DIR = DATA_DIR / "Списки_на_вахту_Excel"


@dataclass
class WaveReport:
    wave_file: str
    arrivals: int
    departures: int
    assignments: list[Assignment]
    unplaced: list[Unplaced]
    notifications: list[Notification]
    returns_available: int


def _ensure_seeded(session) -> None:
    Base.metadata.create_all(bind=engine)
    if session.query(Room).count() == 0:
        seed_database(session, DATA_DIR)


def simulate_all_waves(data_dir: Path = DATA_DIR, wave_dir: Path = WAVE_DIR) -> list[WaveReport]:
    reports = []
    with SessionLocal() as session:
        _ensure_seeded(session)
        state = load_state_from_db(session)

        for path in sorted(wave_dir.glob("Вахта_*.xlsx")):
            arrivals, departures = load_wave_excel(path, state.employees)
            assignments, unplaced, notifications = allocate(arrivals, departures, state)
            save_allocation_result(
                session, state, departures, assignments, notifications, wave_file=path.name,
            )
            returns_available = len(plan_returns(state))
            reports.append(
                WaveReport(
                    wave_file=path.name,
                    arrivals=len(arrivals),
                    departures=len(departures),
                    assignments=assignments,
                    unplaced=unplaced,
                    notifications=notifications,
                    returns_available=returns_available,
                )
            )
    return reports


def print_summary(reports: list[WaveReport]) -> None:
    type_totals: Counter[str] = Counter()
    temp_reason_totals: Counter[str] = Counter()
    unplaced_reason_totals: Counter[str] = Counter()
    notification_totals: Counter[str] = Counter()
    total_arrivals = 0

    print(f"{'Волна':<24} {'Заезд':>6} {'Выезд':>6} {'Постоянно':>9} {'Временно':>9} "
          f"{'На утв.':>8} {'Не хватило':>10}")
    for r in reports:
        total_arrivals += r.arrivals
        wave_types = Counter(a.assignment_type for a in r.assignments)
        type_totals.update(wave_types)
        for a in r.assignments:
            if a.assignment_type == "temporary":
                temp_reason_totals[a.temp_reason] += 1
        for u in r.unplaced:
            unplaced_reason_totals[u.reason] += 1
        for n in r.notifications:
            notification_totals[n.code] += 1
        print(
            f"{r.wave_file:<24} {r.arrivals:>6} {r.departures:>6} "
            f"{wave_types.get('permanent', 0):>9} {wave_types.get('temporary', 0):>9} "
            f"{wave_types.get('needs_approval', 0):>8} {len(r.unplaced):>10}"
        )

    total_placed = sum(type_totals.values())
    total_unplaced = total_arrivals - total_placed

    print()
    print(f"Файлов обработано: {len(reports)}")
    print(f"Итого заездов: {total_arrivals}")
    print(f"  permanent (постоянно):      {type_totals.get('permanent', 0)}")
    print(f"  temporary (временно):       {type_totals.get('temporary', 0)}")
    for reason, count in temp_reason_totals.most_common():
        print(f"      {reason:<15} {count}")
    print(f"  needs_approval (резерв П1, вне профиля подразделения): {type_totals.get('needs_approval', 0)}")
    print(f"  unplaced (не хватило места): {total_unplaced}")
    pending = type_totals.get('temporary', 0) + type_totals.get('needs_approval', 0)
    print(f"  из них ожидают подтверждения коменданта (pending_commandant): {pending}")
    if unplaced_reason_totals:
        print()
        print("Причины нехватки мест:")
        for reason, count in unplaced_reason_totals.most_common():
            print(f"  {count:>4}  {reason}")

    if notification_totals:
        print()
        print("Уведомления руководителю:")
        for code, count in notification_totals.most_common():
            print(f"  {count:>4}  {code}")

    returns = reports[-1].returns_available if reports else 0
    print()
    print(f"Доступных переездов из П4 назад (plan_returns на конец симуляции): {returns}")


def main() -> None:
    reports = simulate_all_waves()
    print_summary(reports)


if __name__ == "__main__":
    main()
