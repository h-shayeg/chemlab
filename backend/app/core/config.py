import secrets
from functools import lru_cache
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = secrets.token_urlsafe(32)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_ignore_empty=True, extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    domain: str = "localhost"
    database_url: str = "postgresql+asyncpg://chemlab:chemlab@localhost:5432/chemlab"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = ""
    jwt_ttl_minutes: int = 60
    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    telegram_legacy_bot_tokens: str = ""
    telegram_webhook_secret: str = ""
    # Comma-separated Telegram user ids that may open the admin panel.
    admin_telegram_ids: str = ""
    webapp_url: str = ""
    auth_max_age_seconds: int = 86400
    rate_limit_auth_per_min: int = 10
    rate_limit_user_per_min: int = 120
    required_channel_id: str = ""
    channel_url: str = ""
    # Any S3-compatible store. Empty access key = file features answer 503.
    s3_endpoint_url: str = ""
    # Address the browser uses for presigned URLs; empty = same as s3_endpoint_url.
    s3_public_endpoint_url: str = ""
    s3_region: str = "us-east-1"
    s3_bucket: str = "chemlab-files"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_addressing_style: Literal["path", "virtual", "auto"] = "path"
    max_upload_bytes: int = 500 * 1024 * 1024

    @property
    def bot_tokens(self) -> list[str]:
        tokens = [self.telegram_bot_token.strip()]
        if self.telegram_legacy_bot_tokens:
            tokens.extend(t.strip() for t in self.telegram_legacy_bot_tokens.split(","))
        return [t for t in tokens if t]

    @property
    def admin_ids(self) -> frozenset[int]:
        parts = (part.strip() for part in self.admin_telegram_ids.split(","))
        return frozenset(int(part) for part in parts if part.isdecimal())

    @property
    def bot_username(self) -> str:
        return self.telegram_bot_username.strip().removeprefix("@")

    @property
    def webapp_url_resolved(self) -> str:
        return self.webapp_url.strip() or f"https://{self.domain}/"

    @model_validator(mode="after")
    def _validate_auth(self) -> Self:
        if self.app_env == "prod":
            if len(self.jwt_secret) < 32:
                msg = "jwt_secret must be at least 32 characters in prod"
                raise ValueError(msg)
            if not self.telegram_bot_token.strip():
                msg = "telegram_bot_token is required in prod"
                raise ValueError(msg)
            if not self.telegram_webhook_secret.strip():
                msg = "telegram_webhook_secret is required in prod"
                raise ValueError(msg)
        elif not self.jwt_secret:
            self.jwt_secret = _DEV_JWT_SECRET
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
