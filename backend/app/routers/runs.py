"""Создание запусков и доступ только к своим данным и файлам."""

from fastapi import (
    APIRouter, BackgroundTasks, Depends, HTTPException, Request,
)
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import DATA_DIR
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Run, User
from app.repository import Repository
from app.schemas import FileOutput, ResultOutput, RunInput, RunOutput
from app.solvers import TASKS
from app.worker import dispatch_run

router = APIRouter(prefix="/runs", tags=["Запуски"])


def owned_run(repository: Repository, run_id: str, user_id: int) -> Run:
    """Вернуть свой запуск или одинаковый 404 для чужого и отсутствующего."""
    run = repository.get_run(run_id, user_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Запуск не найден")
    return run


@router.post("", response_model=RunOutput, status_code=202)
def create_run(
    values: RunInput,
    request: Request,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
):
    """Проверить параметры, записать запуск и вернуть 202 без ожидания."""
    task = TASKS.get(values.task_type)
    if task is None:
        raise HTTPException(status_code=404, detail="Тип задачи не найден")
    try:
        parameters = task["parameters"].model_validate(values.parameters)
    except ValidationError as error:
        raise HTTPException(
            status_code=422, detail=error.errors(include_context=False),
        ) from error
    run = Repository(session).create_run(
        user.id, values.task_type, parameters.model_dump(mode="json"),
    )
    background_tasks.add_task(
        dispatch_run, request.app.state.pool, run.id,
    )
    return run


@router.get("", response_model=list[RunOutput])
def list_runs(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
):
    """Получить историю запусков текущего пользователя."""
    return Repository(session).list_runs(user.id)


@router.get("/{run_id}", response_model=RunOutput)
def get_run(
    run_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
):
    """Посмотреть состояние своего запуска или описание его ошибки."""
    return owned_run(Repository(session), run_id, user.id)


@router.get("/{run_id}/result", response_model=ResultOutput)
def get_result(
    run_id: str,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
):
    """Показать результат и адреса файлов завершённого своего запуска."""
    repository = Repository(session)
    run = owned_run(repository, run_id, user.id)
    if run.status != "succeeded":
        raise HTTPException(
            status_code=409,
            detail=run.error or f"Результат не готов: {run.status}",
        )
    result = repository.get_result(run.id)
    if result is None:
        raise HTTPException(status_code=404, detail="Результат не найден")
    return ResultOutput(
        run_id=run.id, data=result.data,
        files=[
            FileOutput(
                id=file.id, filename=file.filename,
                download_url=f"/runs/{run.id}/files/{file.id}",
            )
            for file in repository.list_files(result.id)
        ],
    )


@router.get("/{run_id}/files/{file_id}")
def download_file(
    run_id: str,
    file_id: int,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
):
    """Скачать файл только своего результата по его числовому ID."""
    repository = Repository(session)
    run = owned_run(repository, run_id, user.id)
    result = repository.get_result(run.id)
    if run.status != "succeeded" or result is None:
        raise HTTPException(status_code=409, detail="Результат не готов")
    files = repository.list_files(result.id)
    file = next((item for item in files if item.id == file_id), None)
    if file is None:
        raise HTTPException(status_code=404, detail="Файл не найден")
    path = (DATA_DIR / file.path).resolve()
    if not path.is_relative_to(DATA_DIR) or not path.is_file():
        raise HTTPException(status_code=404, detail="Файл не найден")
    return FileResponse(
        path=path, filename=file.filename, media_type="application/json",
    )
