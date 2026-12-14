"""Проверка Bearer-токена через Depends, как в примерах лекций."""

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import utc_now
from app.database import get_db
from app.models import User
from app.repository import Repository
from app.security import hash_token


def get_current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_db),
) -> User:
    """Разрешить запрос только владельцу действующего токена из БД."""
    error = HTTPException(
        status_code=401, detail="Требуется действующий Bearer-токен",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not authorization or not authorization.startswith("Bearer "):
        raise error
    value = authorization.removeprefix("Bearer ").strip()
    token = Repository(session).find_token(hash_token(value))
    if token is None or token.expires_at <= utc_now():
        raise error
    user = session.get(User, token.user_id)
    if user is None:
        raise error
    return user
