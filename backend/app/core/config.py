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
    BEDROCK_EMBED_REGION: str = "ap-south-1"  # Titan not in ap-southeast-1
    BEDROCK_EMBED_MODEL_ID: str = "amazon.titan-embed-text-v2:0"
    # Microsoft Entra (optional — Integrations tab gates on these)
    AUTH_MICROSOFT_ENTRA_ID_ID: str = ""
    AUTH_MICROSOFT_ENTRA_ID_SECRET: str = ""
    AUTH_MICROSOFT_ENTRA_ID_ISSUER: str = ""  # https://login.microsoftonline.com/<tenant>/v2.0
    PUBLIC_BASE_URL: str = "http://localhost:3000"  # OAuth redirect base
    APP_TIMEZONE: str = "Asia/Kolkata"
    FRONTEND_ORIGIN: str = "http://localhost:3000"  # CORS
    COOKIE_SECURE: bool = False  # set true behind HTTPS in prod
    SESSION_TTL_DAYS: int = 7
    SCHEDULER_ENABLED: bool = True  # conftest sets false so cron jobs never start in tests
    # Notification delivery (all optional — every channel no-ops until configured)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = ""
    TEAMS_WEBHOOK_URL: str = ""
    SLACK_WEBHOOK_URL: str = ""

    @property
    def notify_status(self) -> dict:
        return {
            "email": bool(self.SMTP_HOST and self.SMTP_FROM),
            "teams": bool(self.TEAMS_WEBHOOK_URL),
            "slack": bool(self.SLACK_WEBHOOK_URL),
        }

    @property
    def microsoft_enabled(self) -> bool:
        return bool(self.AUTH_MICROSOFT_ENTRA_ID_ID and self.AUTH_MICROSOFT_ENTRA_ID_SECRET
                    and self.AUTH_MICROSOFT_ENTRA_ID_ISSUER)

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
