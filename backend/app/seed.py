"""Первичное заполнение БД: python -m app.seed."""

from app.database import SessionLocal, initialize_database
from app.models import TaskType, User
from app.repository import Repository
from app.security import hash_password
from app.solvers import TASKS

USERS = {"alice": "alice123", "bob": "bob123"}


def seed_database() -> None:
    """Добавить учебных пользователей и обновить описания типов задач."""
    initialize_database()
    with SessionLocal() as session:
        repository = Repository(session)
        for username, password in USERS.items():
            if repository.find_user(username) is None:
                session.add(User(
                    username=username, password_hash=hash_password(password),
                ))
        for name, task in TASKS.items():
            record = session.get(TaskType, name)
            if record is None:
                record = TaskType(name=name)
                session.add(record)
            record.description = task["description"]
            record.parameter_schema = task["parameters"].model_json_schema()
            record.result_schema = task["result"].model_json_schema()
        session.commit()


if __name__ == "__main__":
    seed_database()
    print("База данных заполнена. Пользователи: alice, bob.")
