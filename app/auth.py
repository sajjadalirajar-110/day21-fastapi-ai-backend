import base64
import binascii
import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, cast

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.repositories import get_user_by_username

Role = Literal["admin", "user"]

logger = logging.getLogger("app")
bearer_scheme = HTTPBearer(auto_error=False)
DEFAULT_AUTH_SECRET_KEY = "dev-only-change-me-32-byte-secret"
PBKDF2_ITERATIONS = 390_000


class AuthenticatedUser(BaseModel):
    id: int
    username: str
    role: Role


class TokenPayload(BaseModel):
    sub: str
    role: Role


def get_auth_secret_key() -> str:
    secret_key = get_settings().auth_secret_key
    if secret_key == DEFAULT_AUTH_SECRET_KEY:
        logger.warning(
            "AUTH_SECRET_KEY is using the development default; "
            "set a strong secret in production",
        )
    return secret_key


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return (
        f"pbkdf2_sha256${PBKDF2_ITERATIONS}"
        f"${base64.b64encode(salt).decode('ascii')}"
        f"${base64.b64encode(password_hash).decode('ascii')}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations_text, salt_text, hash_text = stored_hash.split("$")
        iterations = int(iterations_text)
        salt = base64.b64decode(salt_text, validate=True)
        expected_hash = base64.b64decode(hash_text, validate=True)
    except (ValueError, binascii.Error):
        return False

    if algorithm != "pbkdf2_sha256" or iterations <= 0:
        return False

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(password_hash, expected_hash)


def create_access_token(
    subject: str,
    role: Role,
    *,
    expires_delta: timedelta | None = None,
    secret_key: str | None = None,
) -> str:
    now = datetime.now(UTC)
    if expires_delta is None:
        expires_delta = timedelta(
            minutes=get_settings().auth_token_expire_minutes,
        )

    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(
        payload,
        secret_key or get_auth_secret_key(),
        algorithm="HS256",
    )


def verify_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(
            token,
            get_auth_secret_key(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "role"]},
        )
        subject = payload["sub"]
        role = payload["role"]
        if not isinstance(subject, str) or role not in {"admin", "user"}:
            raise ValueError("Invalid token claims")
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return TokenPayload(sub=subject, role=cast(Role, role))


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_access_token(credentials.credentials)
    user = get_user_by_username(db, payload.sub)
    if user is None or user.role != payload.role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthenticatedUser(
        id=user.id,
        username=user.username,
        role=cast(Role, user.role),
    )


def require_role(required_role: Role):
    def role_dependency(
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> AuthenticatedUser:
        if current_user.role != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role",
            )
        return current_user

    return role_dependency
