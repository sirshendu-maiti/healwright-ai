from __future__ import annotations

import base64
import hashlib
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
SCRIPTS_DIR = BASE_DIR / "scripts"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
REPORTS_DIR = DATA_DIR / "reports"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "HealWright AI"
    APP_ENV: str = "development"
    SECRET_KEY: str = "dev-insecure-change-me-32-byte-minimum-secret-key"
    ENCRYPTION_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALGORITHM: str = "HS256"

    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'healwright.db').as_posix()}"
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    ALLOW_PRIVATE_NETWORK_TARGETS: bool = True
    DEMO_APP_URL: str = "http://127.0.0.1:3001"
    ENABLE_SEMANTIC_SIMILARITY: bool = False
    EXECUTION_TIMEOUT_SECONDS: int = 120

    ADMIN_EMAIL: str = "admin@healwright.ai"
    ADMIN_PASSWORD: str = "Admin@123456!"

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def fernet_key(self) -> bytes:
        if self.ENCRYPTION_KEY:
            raw = self.ENCRYPTION_KEY.encode("utf-8")
            # Ensure valid 32-byte urlsafe base64 key
            if len(raw) == 44:
                return raw
        digest = hashlib.sha256(self.SECRET_KEY.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
