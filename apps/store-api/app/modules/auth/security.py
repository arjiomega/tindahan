from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import get_settings

from .models import User

ALGORITHM = "HS256"
ISSUER = "tindahan"


@lru_cache
def _get_password_hash() -> PasswordHash:
    if get_settings().app_env == "test":
        return PasswordHash(
            (
                Argon2Hasher(
                    time_cost=1,
                    memory_cost=8192,
                    parallelism=1,
                ),
            ),
        )
    return PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _get_password_hash().hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _get_password_hash().verify(password, password_hash)


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "role": str(user.role),
        "iss": ISSUER,
        "iat": now,
        "exp": now
        + timedelta(
            minutes=settings.access_token_expire_minutes,
        ),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[ALGORITHM],
        issuer=ISSUER,
    )
