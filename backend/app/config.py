from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    redis_url: str = "redis://localhost:6379/0"
    # Safety net: drop keys if refresh never runs (~36h).
    cache_ttl_seconds: int = 60 * 60 * 36
    refresh_interval_seconds: int = 60 * 60 * 24
    user_agent: str = (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )
    http_timeout: float = 25.0
    max_pages_per_query: int = 2


settings = Settings()
