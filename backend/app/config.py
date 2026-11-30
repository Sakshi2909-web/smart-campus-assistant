from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    SCRAPINGDOG_API_KEY: str = ""
    SCRAPE_ALLOWED_DOMAINS: str = ""
    SCRAPINGDOG_TIMEOUT: float = 20.0
    SCRAPINGDOG_MAX_RETRIES: int = 2
    SCRAPINGDOG_CACHE_TTL: int = 1800
    SCRAPINGDOG_DAILY_CREDIT_LIMIT: int = 100
    SCRAPINGDOG_MAX_CREDITS_PER_RUN: int = 30
    SCRAPINGDOG_SCHEDULER_ENABLED: bool = True
    SCRAPINGDOG_DEFAULT_INTERVAL_MINUTES: int = 360
    JWT_SECRET: str = "dev-secret-change-me"
    ADMIN_EMAIL: str = "admin@campus.edu"
    ADMIN_PASSWORD: str = "Admin@12345"
    CORS_ORIGINS: str = "http://localhost:5173"
    DATABASE_URL: str = "sqlite:///./campus.db"
    EMBED_MODEL: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

settings = Settings()
