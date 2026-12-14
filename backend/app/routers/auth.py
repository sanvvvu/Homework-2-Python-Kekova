"""Выдача ограниченного по времени токена."""

from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import TOKEN_SECONDS, utc_now
from app.database import get_db
from app.repository import Repository
from app.schemas import LoginInput, TokenOutput
from app.security import hash_token, verify_password

router = APIRouter(prefix="/auth", tags=["Аутентификация"])


@router.post("/login", response_model=TokenOutput)
def login(values: LoginInput, session: Session = Depends(get_db)):
    """Проверить пароль и выдать случайный токен на один час."""
    repository = Repository(session)
    user = repository.find_user(values.username)
    if user is None or not verify_password(
        values.password, user.password_hash,
    ):
        raise HTTPException(
            status_code=401, detail="Неверный логин или пароль",
        )
    value = str(uuid4())
    expires_at = utc_now() + timedelta(seconds=TOKEN_SECONDS)
    repository.add_token(user.id, hash_token(value), expires_at)
    return TokenOutput(access_token=value, expires_at=expires_at)
