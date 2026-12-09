"""Сброс демо-БД к исходному состоянию.

Таблицы внутри файла backend/shift_happens.db пересоздаются (drop_all/create_all)
и заново заполняются тем же кодом, что и backend/seed.py. Файл БД не удаляется,
поэтому запущенный uvicorn продолжает работать без перезапуска.

Запуск: python scripts/reset_demo.py (из любого каталога, venv подхватывается сам).
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
VENV_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _ensure_venv() -> None:
    """Если зависимости не видны текущему python, перезапускаемся из backend/.venv."""
    try:
        import sqlalchemy  # noqa: F401
        return
    except ImportError:
        pass
    if VENV_PYTHON.exists() and not os.environ.get("RESET_DEMO_REEXEC"):
        os.environ["RESET_DEMO_REEXEC"] = "1"  # защита от бесконечного перезапуска
        sys.exit(subprocess.call([str(VENV_PYTHON), str(Path(__file__).resolve())]))
    sys.exit("Ошибка: не найден python с установленными зависимостями. "
             "Создайте окружение: python -m venv backend/.venv и pip install -r backend/requirements.txt")


def main() -> None:
    _ensure_venv()
    sys.path.insert(0, str(BACKEND))
    import seed  # тот же загрузчик, что и `python seed.py`
    from app.db import Base, SessionLocal, engine

    print(f"Сброс демо-БД: {engine.url.database}")
    Base.metadata.drop_all(bind=engine)
    print("Таблицы очищены.")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        seed.seed_database(session)
    print("Данные загружены заново: справочники, комнаты, койки, сотрудники, гости, спорт, пользователи.")
    print("Готово. Запущенный сервер перезапускать не нужно; обновите страницу в браузере и войдите заново при необходимости.")


if __name__ == "__main__":
    main()
