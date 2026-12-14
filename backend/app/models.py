"""Таблицы всех сущностей приложения в SQLAlchemy 2."""

from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Общая база декларативных ORM-моделей."""


class User(Base):
    """Пользователь из заранее заданного списка."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))


class Token(Base):
    """Хеш идентификатора токена, его владелец и срок действия."""

    __tablename__ = "tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    value_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class TaskType(Base):
    """Описание алгоритма и схемы его входа и результата."""

    __tablename__ = "task_types"

    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    description: Mapped[str] = mapped_column(String(300))
    parameter_schema: Mapped[dict] = mapped_column(JSON)
    result_schema: Mapped[dict] = mapped_column(JSON)


class Run(Base):
    """Запуск задачи с параметрами, состоянием и возможной ошибкой."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    task_type: Mapped[str] = mapped_column(ForeignKey("task_types.name"))
    parameters: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    error: Mapped[str | None] = mapped_column(String(2000))


class Result(Base):
    """Результат завершённого запуска в базе данных."""

    __tablename__ = "results"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id"), unique=True)
    data: Mapped[dict] = mapped_column(JSON)


class ResultFile(Base):
    """Файл результата и его относительный путь в каталоге данных."""

    __tablename__ = "result_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    result_id: Mapped[int] = mapped_column(ForeignKey("results.id"))
    filename: Mapped[str] = mapped_column(String(200))
    path: Mapped[str] = mapped_column(String(300))
