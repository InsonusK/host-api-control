"""Application configuration using pydantic-settings.

Supports environment variables and .env files with strong typing.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="infrastructure-api", description="Application name")
    environment: Literal["development", "staging", "production"] = Field(
        default="development", description="Runtime environment"
    )
    debug: bool = Field(default=False, description="Enable debug mode")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", description="Logging level"
    )

    # Server settings
    host: str = Field(default="0.0.0.0", description="Server bind host")
    port: int = Field(default=8000, ge=1, le=65535, description="Server bind port")

    # Security / CORS
    allowed_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:4200"],
        description="Allowed CORS origins for Angular frontend",
    )

    # Command execution settings
    command_timeout: int = Field(
        default=300, ge=1, le=3600, description="Default command execution timeout in seconds"
    )
    max_command_output: int = Field(
        default=1_000_000,
        ge=1,
        description="Maximum bytes of stdout/stderr to capture per command",
    )

    # Infrastructure config
    config_path: str = Field(
        default="configs/infrastructure.yaml",
        description="Path to infrastructure YAML configuration",
    )
    makefile_path: str = Field(
        default="configs/Makefile", description="Path to Makefile for make runner"
    )

    # Feature flags for future auth
    auth_enabled: bool = Field(
        default=False, description="Enable authentication (future feature)"
    )
    jwt_secret: str = Field(default="change-me-in-production", description="JWT signing secret")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expiration_minutes: int = Field(
        default=60, ge=1, description="JWT token expiration in minutes"
    )

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


# Global settings instance (initialized lazily via dependency injection in production)
_settings: Settings | None = None


def get_settings() -> Settings:
    """Return cached Settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings() -> Settings:
    """Force reload settings from environment (useful for testing)."""
    global _settings
    _settings = Settings()
    return _settings
