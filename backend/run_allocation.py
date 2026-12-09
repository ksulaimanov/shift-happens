"""Прогон allocate() по всем волнам вахтовых списков и сводка результатов.

Запуск: python backend/run_allocation.py
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from allocation import Unplaced, allocate, apply_assignments, build_initial_state, load_wave_excel

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "source"
WAVE_DIR = DATA_DIR / "Списки_на_вахту_Excel"


@dataclass
class WaveReport:
    wave_file: str
    arrivals: int
    departures: int
    placed: int
    unplaced: list[Unplaced]


def simulate_all_waves(data_dir: Path = DATA_DIR, wave_dir: Path = WAVE_DIR) -> list[WaveReport]:
    state = build_initial_state(data_dir)
    reports = []
    for path in sorted(wave_dir.glob("Вахта_*.xlsx")):
        arrivals, departures = load_wave_excel(path, state.employees)
        assignments, unplaced = allocate(arrivals, departures, state)
        apply_assignments(state, departures, assignments)
        reports.append(
            WaveReport(
                wave_file=path.name,
                arrivals=len(arrivals),
                departures=len(departures),
                placed=len(assignments),
                unplaced=unplaced,
            )
        )
    return reports


def print_summary(reports: list[WaveReport]) -> None:
    total_arrivals = 0
    total_placed = 0
    reason_counter: Counter[str] = Counter()

    print(f"{'Волна':<24} {'Заезд':>6} {'Выезд':>6} {'Заселено':>9} {'Не хватило':>10}")
    for r in reports:
        total_arrivals += r.arrivals
        total_placed += r.placed
        for u in r.unplaced:
            reason_counter[u.reason] += 1
        print(f"{r.wave_file:<24} {r.arrivals:>6} {r.departures:>6} {r.placed:>9} {len(r.unplaced):>10}")

    total_unplaced = total_arrivals - total_placed
    print()
    print(f"Файлов обработано: {len(reports)}")
    print(f"Итого заездов: {total_arrivals}")
    print(f"Итого заселено: {total_placed}")
    print(f"Итого не хватило места: {total_unplaced}")
    if reason_counter:
        print()
        print("Причины нехватки мест:")
        for reason, count in reason_counter.most_common():
            print(f"  {count:>4}  {reason}")


def main() -> None:
    reports = simulate_all_waves()
    print_summary(reports)


if __name__ == "__main__":
    main()
