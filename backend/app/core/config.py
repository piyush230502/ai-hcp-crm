from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AI-First CRM - HCP Module"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    # MySQL connection settings
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "ai_hcp_crm"
    DATABASE_URL: str | None = None
    SQLALCHEMY_ECHO: bool = False

    # OpenAI / LLM configuration (verified official OpenAI API model IDs)
    OPENAI_API_KEY: str = ""
    OPENAI_PRIMARY_MODEL: str = "gpt-6-luna"
    OPENAI_OPTIONAL_MODEL: str = "gpt-5.6-luna"

    # Admin password gate (stateless HMAC-signed session, no DB table required)
    CRM_PASSWORD: str = ""
    SESSION_SECRET_KEY: str = ""
    SESSION_EXPIRE_MINUTES: int = 30
    SESSION_COOKIE_NAME: str = "crm_session"
    SESSION_COOKIE_SECURE: bool = False

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return explicit DATABASE_URL override or build a MySQL PyMySQL URL safely."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return URL.create(
            drivername="mysql+pymysql",
            username=self.MYSQL_USER,
            password=self.MYSQL_PASSWORD,
            host=self.MYSQL_HOST,
            port=self.MYSQL_PORT,
            database=self.MYSQL_DATABASE,
            query={"charset": "utf8mb4"},
        ).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    """Load and cache environment-backed application settings."""
    return Settings()


settings = get_settings()
