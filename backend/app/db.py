"""Движок и сессии SQLAlchemy. Путь к БД можно переопределить (тесты,
отдельный файл для seed), поэтому engine собирается фабрикой, а не только
одним модульным синглтоном."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "shift_happens.db"


def make_engine(db_url: str | None = None):
    url = db_url or f"sqlite:///{DEFAULT_DB_PATH}"
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
