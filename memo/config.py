"""설정. 환경 변수가 .env보다 우선합니다."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://localhost:5432/memo"
    model: str = "practice"
    model_timeout: float = 30


settings = Settings()
