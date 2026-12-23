import os

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


def ai_enabled():
    key = os.getenv("GROQ_API_KEY", "").strip()
    return bool(key and key != "your-groq-api-key")


class Settings(BaseSettings):
    DATABASE_URL: str

    @property
    def local(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite+aiosqlite:")

    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)
    DEBUG_SQL: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )


settings = Settings()
