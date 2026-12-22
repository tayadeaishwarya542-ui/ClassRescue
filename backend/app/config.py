from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ClassRescue"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str = "sqlite:///./classrescue.db"

    JWT_SECRET_KEY: str = "classrescue-dev-secret-change-in-production-32chars-min"
    JWT_REFRESH_SECRET_KEY: str = "classrescue-dev-refresh-change-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    AI_PROVIDER: str = "auto"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True

    AUTH_RATE_LIMIT_PER_MINUTE: int = 20
    AI_RATE_LIMIT_PER_MINUTE: int = 30

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_FROM_EMAIL)

    @property
    def active_ai_provider(self) -> str:
        provider = (self.AI_PROVIDER or "auto").lower()
        if provider == "gemini" and self.GEMINI_API_KEY:
            return "gemini"
        if provider == "openai" and self.OPENAI_API_KEY:
            return "openai"
        if provider == "auto":
            if self.GEMINI_API_KEY:
                return "gemini"
            if self.OPENAI_API_KEY:
                return "openai"
        return "fallback_nlp"


@lru_cache()
def get_settings() -> Settings:
    return Settings()

