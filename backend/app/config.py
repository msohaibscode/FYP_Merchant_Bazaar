from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str

    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # Super Admin credentials — loaded from .env only, never hardcoded
    ADMIN_EMAIL: str
    ADMIN_PASSWORD: str

    # Cloudinary image storage
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: str

    # AI Salesman Engine (Groq & optional ElevenLabs Realtime)
    GROQ_API_KEY: str = ""
    GROQ_PRIMARY_MODEL: str = "qwen/qwen3.8-27b"
    GROQ_FALLBACK_MODEL: str = "openai/gpt-oss-20b"
    ELEVENLABS_API_KEY: str = ""
    ELEVENLABS_AGENT_ID: str = ""
    ELEVENLABS_TOOL_SECRET: str = ""
    # JSON map of store_slug -> tool_secret, e.g. '{"sohaibstore":"..."}'
    ELEVENLABS_STORE_SECRETS: str = ""
    # Optional gender-matched ElevenLabs voice IDs (when overrides are enabled on agent)
    ELEVENLABS_MALE_VOICE_ID: str = ""
    ELEVENLABS_FEMALE_VOICE_ID: str = ""

    # Module 11 — provider resilience budgets
    PROVIDER_TIMEOUT_SECONDS: float = 12.0
    PROVIDER_RETRIES: int = 2
    BREAKER_FAILURE_THRESHOLD: int = 4
    BREAKER_RESET_SECONDS: float = 30.0

    # Module 11 — per-tenant AI usage budgets (daily)
    TENANT_DAILY_LLM_CALL_LIMIT: int = 2000
    TENANT_DAILY_LLM_TOKEN_LIMIT: int = 2000000
    TENANT_DAILY_TTS_CHAR_LIMIT: int = 200000

    # App
    APP_NAME: str = "Merchant Bazaar"
    BASE_DOMAIN: str = "merchantbazaar.com"
    FRONTEND_URL: str = "http://localhost:3000"

    # SMTP Email Notifications
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "Merchant Bazaar"
    SMTP_USE_TLS: bool = True

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
