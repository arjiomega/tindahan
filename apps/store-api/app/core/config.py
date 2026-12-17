from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(
        validation_alias="ENV",
    )

    database_url: SecretStr = Field(
        validation_alias="DATABASE_URL",
    )

    log_level: str = Field(
        default="INFO",
        validation_alias="LOG_LEVEL",
    )

    cors_origins: list[str] = Field(
        ...,
        validation_alias="CORS_ORIGINS",
    )

    sql_echo: bool = Field(
        default=False,
        validation_alias="SQL_ECHO",
    )

    jwt_secret: SecretStr = Field(
        ...,
        validation_alias="JWT_SECRET",
    )

    access_token_expire_minutes: int = Field(
        default=720,
        validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
