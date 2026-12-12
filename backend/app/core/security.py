from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(
    subject: str | int,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_minutes: Optional[int] = None,
) -> str:
    settings = get_settings()
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload: Dict[str, Any] = {"sub": str(subject), "exp": expire}
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def _get_fernet() -> Fernet:
    return Fernet(get_settings().fernet_key)


def encrypt_secret(data: Dict[str, Any] | str) -> str:
    serialized = data if isinstance(data, str) else json.dumps(data)
    return _get_fernet().encrypt(serialized.encode("utf-8")).decode("utf-8")


def decrypt_secret(token: str) -> Dict[str, Any]:
    if not token:
        return {}
    try:
        raw = _get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
        return json.loads(raw)
    except (InvalidToken, json.JSONDecodeError):
        return {}


def mask_secret_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return a frontend-safe view of auth configuration with all sensitive fields masked."""
    sensitive_keys = {"password", "token", "secret", "api_key", "authorization", "cookie"}
    masked: Dict[str, Any] = {}
    for k, v in data.items():
        if any(sk in k.lower() for sk in sensitive_keys):
            masked[k] = "••••••••" if v else ""
        elif isinstance(v, dict):
            masked[k] = mask_secret_dict(v)
        else:
            masked[k] = v
    return masked
