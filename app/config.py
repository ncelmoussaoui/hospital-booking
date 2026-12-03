from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    APP_ENV: str = "development"
    # Eigene Datenbank nur für die Tests (wird bei jedem Test geleert!).
    # Leer lassen = gleiche Adresse wie DATABASE_URL, aber Datenbank "hospital_test".
    TEST_DATABASE_URL: str | None = None

    # Werte kommen aus der Datei .env (Pydantic-v2-Schreibweise)
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
