"""Хеширование паролей и токенов без дополнительных зависимостей."""

import hashlib
import hmac
from uuid import uuid4


def hash_password(password: str, salt: str | None = None) -> str:
    """Получить PBKDF2-хеш пароля со случайной солью."""
    salt = salt or uuid4().hex
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt.encode(), 200_000,
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Проверить пароль, используя соль из сохранённого хеша."""
    salt = stored_hash.split("$", maxsplit=1)[0]
    return hmac.compare_digest(hash_password(password, salt), stored_hash)


def hash_token(token: str) -> str:
    """Получить SHA-256-хеш случайного идентификатора токена."""
    return hashlib.sha256(token.encode()).hexdigest()
