from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    gemini_api_key: str
    usda_api_key: str
    # Ingreso (AD-4). Los correos permitidos van separados por comas
    supabase_url: str = ""
    allowed_emails: str = ""
    # La versión de demostración: entra cualquiera como invitado, con su propia base
    demo: bool = False
    demo_visitor_limit: int = 30
    demo_daily_limit: int = 150
    llm_provider: str = "gemini"
    speech_provider: str = "gemini"
    llm_model: str = "gemini-3.1-flash-lite"
    llm_fallback_model: str = "gemini-3.5-flash-lite"


@lru_cache
def get_settings() -> Settings:
    return Settings()
