from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Footflow API"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://footflow:change_me_local_only@localhost:5432/footflow"
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    cors_origins: str = "http://localhost:3000"\n    factory_timezone: str = "Asia/Kolkata"
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
