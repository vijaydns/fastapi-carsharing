"""Environment-driven configuration (Rule 01).

All settings are read once and cached so that no module reads ``os.environ``
directly. Import :func:`get_settings` instead of instantiating ``Settings``.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Sentinel default, not a credential: `validate_for_deployment()` refuses to boot
# with it outside local/test, and every deployment must inject JWT_SECRET. It is
# >= 32 bytes so local runs do not trip PyJWT's key-length warning.
_INSECURE_JWT_SECRET = "insecure-local-development-only-secret"  # noqa: S105
_LOCAL_ENVIRONMENTS = frozenset({"local", "test"})


class Settings(BaseSettings):
    """Runtime configuration.

    Values come from the process environment (or a local ``.env`` file) and are
    validated on construction so a misconfigured deployment fails at boot
    rather than on the first request.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    service_name: str = "carsharing-api"
    environment: Literal["local", "test", "staging", "production"] = "local"

    database_url: str = "sqlite:///./data/carsharing.db"
    database_echo: bool = False

    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = Field(default=30, ge=0)

    log_level: str = "INFO"
    log_backend: Literal["local", "cloudwatch", "opensearch"] = "local"

    jwt_secret: str = _INSECURE_JWT_SECRET
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    jwt_ttl_seconds: int = Field(default=3600, gt=0)

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:8000", "http://localhost:8080"]
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Allow ``CORS_ORIGINS`` to be given as a comma-separated string."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_local(self) -> bool:
        return self.environment in _LOCAL_ENVIRONMENTS

    def validate_for_deployment(self) -> None:
        """Reject unsafe defaults outside local/test environments (Rule 03)."""
        if self.is_local:
            return
        if self.jwt_secret == _INSECURE_JWT_SECRET:
            raise RuntimeError(
                "JWT_SECRET must be set to a strong secret when ENVIRONMENT is not local/test."
            )
        if len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters outside local/test.")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    settings = Settings()
    settings.validate_for_deployment()
    return settings
