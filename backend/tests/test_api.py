"""Проверки API, изоляции пользователей, БД и параллельных расчётов."""

import json
import os
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    """Запустить приложение с отдельной временной БД и реальным пулом."""
    os.environ["APP_DATA_DIR"] = str(tmp_path_factory.mktemp("backend_data"))
    from app.main import app

    with TestClient(app) as service:
        yield service


def headers(client, username="alice", password="alice123") -> dict:
    """Получить заголовок с новым действующим токеном пользователя."""
    response = client.post("/auth/login", json={
        "username": username, "password": password,
    })
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def wait_for_runs(client, ids, authorization, timeout=30) -> list:
    """Опрашивать расчёты до конечного состояния с ограничением времени."""
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        runs = [client.get(
            f"/runs/{run_id}", headers=authorization,
        ).json() for run_id in ids]
        if all(run["status"] in {"succeeded", "failed"} for run in runs):
            return runs
        time.sleep(0.1)
    raise AssertionError("Расчёты не завершились за отведённое время")


def test_authentication_and_protected_routes(client):
    """Проверить отказ без токена и при неверных учётных данных."""
    for path in ["/task-types", "/runs", "/health", "/openapi.json"]:
        assert client.get(path).status_code == 401
        assert client.get(path, headers={
            "Authorization": "Bearer nonexistent",
        }).status_code == 401
    assert client.post("/auth/login", json={
        "username": "alice", "password": "wrong",
    }).status_code == 401
    assert client.post("/runs", json={
        "task_type": "busy_loop", "parameters": {"seconds": 1},
    }).status_code == 401


def test_expired_token(client):
    """Проверить, что истёкший токен из БД не даёт доступ."""
    from datetime import timedelta

    from app.config import utc_now
    from app.database import SessionLocal
    from app.repository import Repository
    from app.security import hash_token

    authorization = headers(client)
    value = authorization["Authorization"].removeprefix("Bearer ")
    with SessionLocal() as session:
        token = Repository(session).find_token(hash_token(value))
        token.expires_at = utc_now() - timedelta(seconds=1)
        session.commit()
    assert client.get("/runs", headers=authorization).status_code == 401


def test_task_schemas_and_validation(client):
    """Проверить схемы двух задач и отказ при недопустимых параметрах."""
    from app.schemas import BusyParameters, PiParameters

    assert BusyParameters(seconds=120).seconds == 120
    assert PiParameters(seconds=120).seconds == 120
    authorization = headers(client)
    tasks = client.get("/task-types", headers=authorization).json()
    assert {task["name"] for task in tasks} == {
        "busy_loop", "monte_carlo_pi",
    }
    for task in tasks:
        assert task["parameter_schema"]["properties"]
        assert task["result_schema"]["properties"]
    for name, parameters in [
        ("busy_loop", {"seconds": 0}),
        ("busy_loop", {"seconds": -1}),
        ("busy_loop", {"seconds": "Infinity"}),
        ("busy_loop", {"seconds": 1, "extra": 2}),
        ("monte_carlo_pi", {"seconds": 4}),
        ("monte_carlo_pi", {"seconds": 5, "seed": 1.5}),
    ]:
        assert client.post("/runs", headers=authorization, json={
            "task_type": name, "parameters": parameters,
        }).status_code == 422
    assert client.post("/runs", headers=authorization, json={
        "task_type": "unknown", "parameters": {},
    }).status_code == 404


def test_parallel_runs_results_and_ownership(client):
    """Проверить немедленный запуск, перекрытие расчётов и защиту файлов."""
    alice = headers(client)
    bob = headers(client, "bob", "bob123")
    ids = []
    for task, seconds in [("busy_loop", 6), ("monte_carlo_pi", 5)]:
        started = time.perf_counter()
        response = client.post("/runs", headers=alice, json={
            "task_type": task, "parameters": {"seconds": seconds},
        })
        assert response.status_code == 202
        assert time.perf_counter() - started < 3
        ids.append(response.json()["id"])
    assert client.get("/runs", headers=bob).json() == []
    pending = client.get(f"/runs/{ids[0]}/result", headers=alice)
    assert pending.status_code == 409
    for run_id in ids:
        for suffix in ["", "/result", "/files/1"]:
            assert client.get(
                f"/runs/{run_id}{suffix}", headers=bob,
            ).status_code == 404
            assert client.get(
                f"/runs/{run_id}{suffix}",
            ).status_code == 401
    runs = wait_for_runs(client, ids, alice)
    assert all(run["status"] == "succeeded" for run in runs), runs
    # Интервалы перекрываются: второй расчёт начался до конца первого.
    assert max(run["started_at"] for run in runs) < min(
        run["finished_at"] for run in runs
    )
    listed = client.get("/runs", headers=alice).json()
    assert set(ids).issubset({run["id"] for run in listed})
    for run in runs:
        result = client.get(
            f"/runs/{run['id']}/result", headers=alice,
        ).json()
        assert result["files"]
        elapsed = result["data"]["elapsed_seconds"]
        assert elapsed >= run["parameters"]["seconds"]
        if run["task_type"] == "monte_carlo_pi":
            assert abs(result["data"]["pi_estimate"] - 3.14159) < 0.03
        for file in result["files"]:
            response = client.get(file["download_url"], headers=alice)
            assert response.status_code == 200
            assert json.loads(response.content) == result["data"]
            assert "attachment" in response.headers["content-disposition"]
            assert client.get(
                file["download_url"], headers=bob,
            ).status_code == 404
        assert client.get(
            f"/runs/{run['id']}/files/999999", headers=alice,
        ).status_code == 404


def test_execution_error_is_saved(client):
    """Проверить сохранение исключения решателя и его доступность владельцу."""
    from app.database import SessionLocal
    from app.repository import Repository
    from app.worker import execute_run

    alice = headers(client)
    with SessionLocal() as session:
        repository = Repository(session)
        user = repository.find_user("alice")
        # Обход API только в тесте: некорректная запись вызывает сбой решателя.
        run = repository.create_run(user.id, "busy_loop", {"seconds": -1})
        run_id = run.id
    execute_run(run_id)
    response = client.get(f"/runs/{run_id}", headers=alice).json()
    assert response["status"] == "failed"
    assert "ValidationError" in response["error"]
    assert client.get(
        f"/runs/{run_id}/result", headers=alice,
    ).status_code == 409


def test_seed_is_idempotent_and_entities_have_tables(client):
    """Проверить повторное заполнение БД и наличие всех таблиц сущностей."""
    from sqlalchemy import func, inspect, select

    from app.database import SessionLocal, engine
    from app.models import TaskType, User
    from app.seed import seed_database

    seed_database()
    seed_database()
    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2
        assert session.scalar(select(func.count()).select_from(TaskType)) == 2
    assert set(inspect(engine).get_table_names()) == {
        "users", "tokens", "task_types", "runs", "results", "result_files",
    }


def test_interrupted_run_recovery(client):
    """Проверить перевод незавершённых запусков в failed после остановки."""
    from app.database import SessionLocal
    from app.repository import Repository

    with SessionLocal() as session:
        repository = Repository(session)
        user = repository.find_user("alice")
        run = repository.create_run(user.id, "busy_loop", {"seconds": 1})
        repository.recover_interrupted()
        assert repository.get_run(run.id).status == "failed"
        assert "прерван" in repository.get_run(run.id).error
