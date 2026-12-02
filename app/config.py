from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    APP_ENV: str = "development"

    # Werte kommen aus der Datei .env (Pydantic-v2-Schreibweise)
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
