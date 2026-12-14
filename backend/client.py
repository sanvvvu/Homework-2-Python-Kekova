"""Интерактивная демонстрация API с хоста: python client.py."""

import argparse
from getpass import getpass
import json
from pathlib import Path

import httpx


def request_api(client, method: str, path: str, **kwargs):
    """Выполнить запрос и показать понятную ошибку вместо traceback."""
    response = client.request(method, path, **kwargs)
    response.raise_for_status()
    return response


def authenticate(client) -> str:
    """Запросить учётные данные и установить токен в заголовок клиента."""
    username = input("Логин: ").strip()
    password = getpass("Пароль: ")
    response = request_api(
        client, "POST", "/auth/login",
        json={"username": username, "password": password},
    ).json()
    client.headers["Authorization"] = f"Bearer {response['access_token']}"
    print("Вход выполнен. Токен действует до", response["expires_at"], "UTC")
    return username


def start_runs(client, remembered: dict, username: str) -> None:
    """Отправить несколько расчётов подряд, не ожидая их завершения."""
    count = int(input("Количество запусков: "))
    if count < 1:
        raise ValueError("Количество запусков должно быть положительным")
    for number in range(1, count + 1):
        print(f"Запуск {number}: 1 - busy_loop, 2 - monte_carlo_pi")
        choice = input("Тип: ").strip()
        if choice not in {"1", "2"}:
            raise ValueError("Нужно выбрать 1 или 2")
        task_type = "busy_loop" if choice == "1" else "monte_carlo_pi"
        seconds = float(input("Секунд (для оценки пи не менее 5): "))
        parameters = {"seconds": seconds}
        if choice == "2":
            parameters["seed"] = 42
        run = request_api(client, "POST", "/runs", json={
            "task_type": task_type, "parameters": parameters,
        }).json()
        remembered.setdefault(username, []).append(run["id"])
        print("Принят:", run["id"], run["status"])


def show_statuses(client, identifiers: list[str]) -> None:
    """Запросить статусы всех ID, запомненных для текущего пользователя."""
    if not identifiers:
        print("Запомненных запусков нет. Пункт 5 загрузит историю из сервиса.")
    for run_id in identifiers:
        run = request_api(client, "GET", f"/runs/{run_id}").json()
        print(run_id, run["task_type"], run["status"])
        if run["error"]:
            print("Ошибка:", run["error"])


def show_result(client, identifiers: list[str]) -> None:
    """Показать результат и скачать его файлы, выведя пути на хосте."""
    run_id = input("ID запуска: ").strip()
    if run_id not in identifiers:
        print("Этот ID не запомнен. Принадлежность проверит сервис.")
    run = request_api(client, "GET", f"/runs/{run_id}").json()
    if run["status"] != "succeeded":
        print("Статус:", run["status"], run["error"] or "")
        return
    result = request_api(client, "GET", f"/runs/{run_id}/result").json()
    print(json.dumps(result["data"], ensure_ascii=False, indent=2))
    directory = Path("downloads") / run_id
    directory.mkdir(parents=True, exist_ok=True)
    for file in result["files"]:
        content = request_api(client, "GET", file["download_url"]).content
        path = directory / Path(file["filename"]).name
        path.write_bytes(content)
        print("Файл на хосте:", path.resolve())


def main() -> None:
    """Показывать меню до выхода; хранить ID отдельно для каждого логина."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    remembered = {}
    username = None
    with httpx.Client(base_url=args.url, timeout=15) as client:
        while True:
            print(
                "\n1 - войти; 2 - типы задач; 3 - несколько запусков;"
                "\n4 - статусы запомненных; 5 - история;"
                " 6 - результат и файлы; 0 - выход",
            )
            choice = input("Выбор: ").strip()
            if choice == "0":
                break
            try:
                if choice == "1":
                    # При неудачном новом входе старый токен не используется.
                    username = None
                    client.headers.pop("Authorization", None)
                    username = authenticate(client)
                    continue
                if username is None:
                    print("Сначала войдите через пункт 1.")
                    continue
                ids = remembered.setdefault(username, [])
                if choice == "2":
                    print(json.dumps(
                        request_api(client, "GET", "/task-types").json(),
                        ensure_ascii=False, indent=2,
                    ))
                elif choice == "3":
                    start_runs(client, remembered, username)
                elif choice == "4":
                    show_statuses(client, ids)
                elif choice == "5":
                    runs = request_api(client, "GET", "/runs").json()
                    remembered[username] = [run["id"] for run in runs]
                    for run in runs:
                        print(run["id"], run["task_type"], run["status"])
                elif choice == "6":
                    show_result(client, ids)
                else:
                    print("Неизвестный пункт меню.")
            except httpx.HTTPStatusError as error:
                print("Ответ сервиса:", error.response.status_code,
                      error.response.text)
                if error.response.status_code == 401:
                    username = None
                    client.headers.pop("Authorization", None)
                    print("Для продолжения войдите заново.")
            except httpx.RequestError as error:
                print("Не удалось связаться с сервисом:", str(error))
            except ValueError as error:
                print("Ошибка ввода:", str(error))


if __name__ == "__main__":
    main()
