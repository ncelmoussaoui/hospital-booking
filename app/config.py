from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    APP_ENV: str = "development"
    # SQL-Abfragen im Terminal anzeigen? Standard: aus (Datenschutz, siehe database.py)
    SQL_ECHO: bool = False
    # Eigene Datenbank nur für die Tests (wird bei jedem Test geleert!).
    # Leer lassen = gleiche Adresse wie DATABASE_URL, aber Datenbank "hospital_test".
    TEST_DATABASE_URL: str | None = None

    # Login (Schritt 8): Mit diesem geheimen Schlüssel werden die JWT-Tokens
    # unterschrieben. Wer ihn kennt, kann sich als JEDER Benutzer ausgeben
    # -> nur in .env, nie auf GitHub! Mindestens 32 Zeichen.
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Werte kommen aus der Datei .env (Pydantic-v2-Schreibweise)
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()
