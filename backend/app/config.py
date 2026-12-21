from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    database_url: str = "postgresql+psycopg://studio:studio@localhost:5433/studio"
    redis_url: str = "redis://localhost:6380/0"
    object_store_root: str = "./data/object-store"
    operator_password: str = "change-me"
    operator_session_secret: str = "change-me-session-secret"
    token_encryption_key: str = "change-me-token-key"
    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    public_base_url: str = ""


settings = Settings()
