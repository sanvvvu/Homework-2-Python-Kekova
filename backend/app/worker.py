"""Передача вычислений из BackgroundTasks в отдельные процессы."""

from concurrent.futures import Future, ProcessPoolExecutor
import json

from app.config import DATA_DIR, RESULT_DIR
from app.database import SessionLocal
from app.repository import Repository
from app.solvers import TASKS


def execute_run(run_id: str) -> None:
    """В дочернем процессе выполнить задачу и сохранить её результат."""
    with SessionLocal() as session:
        repository = Repository(session)
        try:
            run = repository.set_running(run_id)
            task = TASKS[run.task_type]
            data = task["result"].model_validate(
                task["solver"](run.parameters),
            ).model_dump(mode="json")
            directory = RESULT_DIR / run_id
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / "result.json"
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            repository.finish_run(
                run, data, path.relative_to(DATA_DIR).as_posix(),
            )
        except Exception as error:
            repository.fail_run(
                run_id, f"{type(error).__name__}: {error}",
            )


def dispatch_run(pool: ProcessPoolExecutor, run_id: str) -> None:
    """Поставить расчёт в пул и освободить поток HTTP-сервиса сразу."""
    def handle_completion(future: Future) -> None:
        """Записать ошибку запуска или аварии дочернего процесса."""
        try:
            future.result()
        except Exception as error:
            with SessionLocal() as session:
                Repository(session).fail_run(
                    run_id,
                    f"Ошибка процесса: {type(error).__name__}: {error}",
                )

    try:
        future = pool.submit(execute_run, run_id)
        future.add_done_callback(handle_completion)
    except Exception as error:
        with SessionLocal() as session:
            Repository(session).fail_run(run_id, str(error))
