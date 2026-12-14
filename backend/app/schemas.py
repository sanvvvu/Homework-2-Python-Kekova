"""Схемы входных параметров, результатов и ответов API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class InputModel(BaseModel):
    """Входная модель, отклоняющая неизвестные поля."""

    model_config = ConfigDict(extra="forbid")


class LoginInput(InputModel):
    """Данные для входа по заранее заданному списку пользователей."""

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=100)


class TokenOutput(BaseModel):
    """Токен и срок его действия."""

    access_token: str
    token_type: str = "bearer"
    expires_at: datetime


class BusyParameters(InputModel):
    """Продолжительность тестовых бесполезных вычислений."""

    seconds: float = Field(gt=0, allow_inf_nan=False)


class PiParameters(InputModel):
    """Параметры оценки числа пи методом Монте-Карло."""

    seconds: float = Field(default=5, ge=5, allow_inf_nan=False)
    seed: int = Field(default=42, ge=0, strict=True)


class BusyResult(BaseModel):
    """Число итераций и итог тестовых вычислений."""

    iterations: int
    checksum: int
    elapsed_seconds: float


class PiResult(BaseModel):
    """Оценка пи и число точек в квадрате и четверти круга."""

    samples: int
    inside_circle: int
    pi_estimate: float
    elapsed_seconds: float


class RunInput(InputModel):
    """Тип задачи и параметры, проверяемые схемой выбранного типа."""

    task_type: str = Field(min_length=1)
    parameters: dict


class TaskOutput(BaseModel):
    """Описание задачи и JSON-схемы её входа и результата."""

    name: str
    description: str
    parameter_schema: dict
    result_schema: dict


class RunOutput(BaseModel):
    """Состояние одного запуска без данных других пользователей."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    task_type: str
    parameters: dict
    status: Literal["queued", "running", "succeeded", "failed"]
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error: str | None


class FileOutput(BaseModel):
    """Идентификатор файла и адрес для его скачивания с токеном."""

    id: int
    filename: str
    download_url: str


class ResultOutput(BaseModel):
    """Результат расчёта и связанные с ним файлы."""

    run_id: str
    data: dict
    files: list[FileOutput]
