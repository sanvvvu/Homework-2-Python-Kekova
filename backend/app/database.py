"""Движок SQLAlchemy и отдельная сессия на каждый запрос или процесс."""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.config import DATA_DIR, DATABASE_URL, RESULT_DIR
from app.models import Base

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


@event.listens_for(engine, "connect")
def configure_connection(connection, connection_record) -> None:
    """Включить проверку внешних ключей SQLite для каждого соединения."""
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def initialize_database() -> None:
    """Создать папки и таблицы; существующие данные сохраняются."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


def get_db():
    """Предоставить сессию запросу и закрыть её после ответа."""
    with SessionLocal() as session:
        yield session
