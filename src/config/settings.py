from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or a .env file.

    Field names double as environment variable names (case-insensitive).
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str
    WIKIPEDIA_RATE_LIMIT: float = Field(1.0, gt=0)  # requests per second
    RETRY_COUNT: int = Field(3, ge=1)
    BATCH_SIZE: int = Field(100, ge=1)
    LOG_LEVEL: str = "INFO"


settings = Settings()
