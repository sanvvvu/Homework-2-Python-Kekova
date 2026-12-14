"""Приложение FastAPI: один HTTP-процесс и пул вычислительных процессов."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
import multiprocessing

from fastapi import Depends, FastAPI

from app.config import PROCESS_COUNT
from app.database import SessionLocal, engine
from app.dependencies import get_current_user
from app.repository import Repository
from app.routers import auth, runs, tasks
from app.seed import seed_database


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Подготовить БД и пул процессов и корректно закрыть их при выходе."""
    seed_database()
    with SessionLocal() as session:
        Repository(session).recover_interrupted()
    application.state.pool = ProcessPoolExecutor(
        max_workers=PROCESS_COUNT,
        mp_context=multiprocessing.get_context("spawn"),
    )
    try:
        yield
    finally:
        application.state.pool.shutdown(wait=True)
        engine.dispose()


app = FastAPI(
    title="Домашнее задание 2: вычислительный сервис",
    description="Фоновые расчёты, история запусков и файлы результатов.",
    version="1.0.0", lifespan=lifespan,
    docs_url=None, redoc_url=None, openapi_url=None,
)
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(runs.router)


@app.get("/health", dependencies=[Depends(get_current_user)])
def health():
    """Подтвердить доступность сервиса авторизованному пользователю."""
    return {"status": "ok"}


@app.get("/openapi.json", dependencies=[Depends(get_current_user)])
def openapi_schema():
    """Показать описание API только при действующем токене."""
    return app.openapi()
