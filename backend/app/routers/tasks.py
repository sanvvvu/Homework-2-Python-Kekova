"""Просмотр доступных типов задач и их схем."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.repository import Repository
from app.schemas import TaskOutput

router = APIRouter(
    prefix="/task-types", tags=["Типы задач"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=list[TaskOutput])
def list_task_types(session: Session = Depends(get_db)):
    """Показать схемы параметров и результатов всех решателей."""
    return [
        TaskOutput(
            name=task.name, description=task.description,
            parameter_schema=task.parameter_schema,
            result_schema=task.result_schema,
        )
        for task in Repository(session).list_task_types()
    ]
