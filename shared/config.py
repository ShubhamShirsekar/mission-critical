"""Configuration settings using pydantic-settings."""

from pydantic import Field, validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings with validated enums and timeout/pool defaults."""

    # APP_ENV validated enum (dev|prod|release-sim)
    app_env: str = "dev"

    @validator("app_env")
    def validate_app_env(cls, v):
        """Validate that app_env is one of the allowed values."""
        allowed = {"dev", "prod", "release-sim"}
        if v not in allowed:
            raise ValueError(f"app_env must be one of {allowed}, got {v}")
        return v

    service_name: str = "mc"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    jwt_secret: str = "super-secret-dev-key"

    # Timeout and pool values from §8.1 (all configurable via env, these are defaults)
    database_connect_timeout: float = 2.0
    database_statement_timeout: int = 3000  # ms
    database_pool_size: int = 5
    database_max_overflow: int = 5
    database_pool_timeout: float = 2.0  # seconds
    database_pool_pre_ping: bool = True

    # gateway → records timeouts from §8.1
    records_connect_timeout: float = 0.5  # s
    records_read_timeout: float = 1.5  # s per attempt
    records_max_retries: int = 2
    records_backoff_base: float = 0.1  # s
    records_backoff_cap: float = 0.5  # s
    records_get_deadline: float = 3.0  # s

    model_config = {"env_file": ".env.example", "extra": "ignore"}
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
