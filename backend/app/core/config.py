from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    APP_NAME: str = "TableTap"
    DEBUG: bool = True

    DATABASE_URL: str = "postgresql+asyncpg://tabletap:tabletap@localhost:5432/tabletap"
    JWT_SECRET: str = "dev-secret-change-me-please-32chars"
    JWT_ALG: str = "HS256"

    CUSTOMER_TOKEN_MINUTES: int = 30
    MAX_ACTIVE_ORDERS_PER_SESSION: int = 3
    MAX_ACTIVE_ORDERS_PER_TABLE: int = 8
    STAFF_SESSION_IDLE_DAYS: int = 30

    FRONTEND_BASE_URL: str = "http://localhost:3000"
    API_BASE_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    TIMEZONE: str = "Asia/Karachi"
    MEDIA_DIR: str = "./media"
    MAX_UPLOAD_MB: int = 2

    @property
    def cors_list(self) -> list[str]:
        return [x.strip() for x in self.CORS_ORIGINS.split(",") if x.strip()]

    class Config:
        env_file = ".env"

settings = Settings()