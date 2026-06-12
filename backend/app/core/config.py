from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # backend owns its own .env (backend/.env); frontend has a separate one
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    DATABASE_URL: str
    AUTH_SECRET: str
    AWS_REGION: str = "ap-southeast-1"
    BEDROCK_MODEL_ID: str = "global.anthropic.claude-sonnet-4-5-20250929-v1:0"
    APP_TIMEZONE: str = "Asia/Kolkata"
    FRONTEND_ORIGIN: str = "http://localhost:3000"  # CORS
    COOKIE_SECURE: bool = False  # set true behind HTTPS in prod
    SESSION_TTL_DAYS: int = 7

    @property
    def sqlalchemy_url(self) -> str:
        url = self.DATABASE_URL
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
