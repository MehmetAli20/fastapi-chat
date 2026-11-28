from functools import lru_cache
from pydantic import SecretStr
from pydantic_settings import BaseSettings,SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    app_name: str = "FastAPI Chat"
    llm_model: str = "claude-haiku-5-5"
    llm_api_key: SecretStr
    llm_timeout_seconds: float = 30.0

@lru_cache
def get_settings() -> Settings:
    return Settings()
