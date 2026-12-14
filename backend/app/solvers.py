"""Вычислительные алгоритмы, запускаемые в отдельных процессах."""

import random
import time

from app.schemas import (
    BusyParameters,
    BusyResult,
    PiParameters,
    PiResult,
)


def solve_busy(parameters: dict) -> dict:
    """Выполнять бесполезные вычисления заданное число секунд."""
    values = BusyParameters.model_validate(parameters)
    started = time.perf_counter()
    iterations = 0
    checksum = 1
    while time.perf_counter() - started < values.seconds:
        for _ in range(1000):
            checksum = (checksum * 1664525 + 1013904223) % (2 ** 32)
        iterations += 1000
    return BusyResult(
        iterations=iterations,
        checksum=checksum,
        elapsed_seconds=time.perf_counter() - started,
    ).model_dump()


def solve_pi(parameters: dict) -> dict:
    """Оценить пи случайными точками, вычисляя не менее пяти секунд."""
    values = PiParameters.model_validate(parameters)
    generator = random.Random(values.seed)
    started = time.perf_counter()
    samples = 0
    inside = 0
    while time.perf_counter() - started < values.seconds:
        for _ in range(1000):
            x = generator.random()
            y = generator.random()
            inside += x * x + y * y <= 1
        samples += 1000
    return PiResult(
        samples=samples,
        inside_circle=inside,
        pi_estimate=4 * inside / samples,
        elapsed_seconds=time.perf_counter() - started,
    ).model_dump()


TASKS = {
    "busy_loop": {
        "description": "Бесполезные вычисления в течение заданного времени.",
        "parameters": BusyParameters,
        "result": BusyResult,
        "solver": solve_busy,
    },
    "monte_carlo_pi": {
        "description": "Оценка числа пи методом Монте-Карло, от 5 секунд.",
        "parameters": PiParameters,
        "result": PiResult,
        "solver": solve_pi,
    },
}
