"""Доступ к сущностям через SQLAlchemy: паттерн «Репозиторий»."""

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import utc_now
from app.models import Result, ResultFile, Run, TaskType, Token, User


class Repository:
    """Операции с БД в рамках одной сессии SQLAlchemy."""

    def __init__(self, session: Session):
        """Сохранить сессию текущего запроса или фонового расчёта."""
        self.session = session

    def find_user(self, username: str) -> User | None:
        """Найти пользователя по уникальному имени."""
        return self.session.scalar(
            select(User).where(User.username == username),
        )

    def find_token(self, value_hash: str) -> Token | None:
        """Найти токен по хешу его значения."""
        return self.session.scalar(
            select(Token).where(Token.value_hash == value_hash),
        )

    def add_token(self, user_id: int, value_hash: str, expires_at) -> None:
        """Записать новый токен и зафиксировать транзакцию."""
        self.session.add(Token(
            user_id=user_id, value_hash=value_hash, expires_at=expires_at,
        ))
        self.session.commit()

    def list_task_types(self) -> list[TaskType]:
        """Получить все доступные типы задач."""
        return list(self.session.scalars(
            select(TaskType).order_by(TaskType.name),
        ))

    def create_run(self, user_id: int, name: str, parameters: dict) -> Run:
        """Создать запуск в состоянии queued до передачи в фон."""
        run = Run(
            id=str(uuid4()), user_id=user_id, task_type=name,
            parameters=parameters, status="queued",
            created_at=utc_now(),
        )
        self.session.add(run)
        self.session.commit()
        return run

    def list_runs(self, user_id: int) -> list[Run]:
        """Получить только запуски указанного владельца."""
        return list(self.session.scalars(
            select(Run).where(Run.user_id == user_id)
            .order_by(Run.created_at.desc()),
        ))

    def get_run(self, run_id: str, user_id: int | None = None) -> Run | None:
        """Найти запуск; при передаче владельца проверить принадлежность."""
        query = select(Run).where(Run.id == run_id)
        if user_id is not None:
            query = query.where(Run.user_id == user_id)
        return self.session.scalar(query)

    def set_running(self, run_id: str) -> Run:
        """Отметить начало расчёта и освободить транзакцию до вычислений."""
        run = self.get_run(run_id)
        if run is None:
            raise ValueError("Запуск не найден")
        run.status = "running"
        run.started_at = utc_now()
        self.session.commit()
        return run

    def finish_run(self, run: Run, data: dict, path: str) -> None:
        """Атомарно сохранить результат, метаданные файла и статус."""
        result = Result(run_id=run.id, data=data)
        self.session.add(result)
        self.session.flush()
        self.session.add(ResultFile(
            result_id=result.id, filename="result.json", path=path,
        ))
        run.status = "succeeded"
        run.finished_at = utc_now()
        self.session.commit()

    def fail_run(self, run_id: str, error: str) -> None:
        """Сохранить описание ошибки, откатив незавершённую транзакцию."""
        self.session.rollback()
        run = self.get_run(run_id)
        if run is not None and run.status != "succeeded":
            run.status = "failed"
            run.error = error[:2000]
            run.finished_at = utc_now()
            self.session.commit()

    def get_result(self, run_id: str) -> Result | None:
        """Получить результат запуска после проверки владельца в API."""
        return self.session.scalar(
            select(Result).where(Result.run_id == run_id),
        )

    def list_files(self, result_id: int) -> list[ResultFile]:
        """Получить метаданные файлов выбранного результата."""
        return list(self.session.scalars(
            select(ResultFile).where(ResultFile.result_id == result_id),
        ))

    def recover_interrupted(self) -> None:
        """Завершить ошибкой запуски, прерванные остановкой сервиса."""
        runs = self.session.scalars(
            select(Run).where(Run.status.in_(["queued", "running"])),
        )
        for run in runs:
            run.status = "failed"
            run.error = "Расчёт прерван остановкой сервиса. Запустите заново."
            run.finished_at = utc_now()
        self.session.commit()
