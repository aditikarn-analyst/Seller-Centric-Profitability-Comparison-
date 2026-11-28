"""Password hashing and JWT utilities (README §10).

bcrypt and PyJWT are used directly rather than via passlib, which is
inadequately maintained and whose bcrypt backend is a known breakage source.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt

from app.core.config import settings


#: bcrypt hard-caps input passwords at 72 UTF-8 bytes (bcrypt >= 4 raises ValueError).
BCRYPT_MAX_PASSWORD_BYTES = 72


def hash_password(password: str) -> str:
    """Return a bcrypt hash of the password (enforcing bcrypt's 72-byte limit)."""
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        raise ValueError(
            f"Password must not exceed {BCRYPT_MAX_PASSWORD_BYTES} UTF-8 bytes."
        )
    return bcrypt.hashpw(encoded, bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Constant-time verification of a password against its stored hash.

    Returns False cleanly if the candidate password exceeds bcrypt's 72-byte
    cap or if the stored hash is malformed, rather than raising a 500 error.
    """
    encoded = password.encode("utf-8")
    if len(encoded) > BCRYPT_MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str, expires_minutes: Optional[int] = None
) -> str:
    """Create a signed JWT whose ``sub`` claim identifies the user."""
    minutes = expires_minutes or settings.access_token_expire_minutes
    now = datetime.now(timezone.utc)
    payload = {"sub": str(subject), "iat": now, "exp": now + timedelta(minutes=minutes)}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode/verify a JWT. Raises ``jwt.InvalidTokenError`` on failure."""
    return jwt.decode(
        token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
    )
