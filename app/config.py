from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    # development = lokal · ci = GitHub Actions · demo = Live-Demo mit Testdaten (Schritt 12)
    # production = echter Betrieb mit echten Daten (dann sind z. B. Testdaten verboten)
    APP_ENV: str = "development"
    # SQL-Abfragen im Terminal anzeigen? Standard: aus (Datenschutz, siehe database.py)
    SQL_ECHO: bool = False
    # Eigene Datenbank nur für die Tests (wird bei jedem Test geleert!).
    # Leer lassen = gleiche Adresse wie DATABASE_URL, aber Datenbank "hospital_test".
    TEST_DATABASE_URL: str | None = None

    # Login (Schritt 8): Mit diesem geheimen Schlüssel werden die JWT-Tokens
    # unterschrieben. Wer ihn kennt, kann sich als JEDER Benutzer ausgeben
    # -> nur in .env, nie auf GitHub! Mindestens 32 Zeichen (sonst startet die App nicht).
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Werte kommen aus der Datei .env (Pydantic-v2-Schreibweise)
    model_config = SettingsConfigDict(env_file=".env")

    @field_validator("DATABASE_URL", "TEST_DATABASE_URL")
    @classmethod
    def use_psycopg_driver(cls, url: str | None) -> str | None:
        """Hoster wie Neon/Render geben Adressen wie "postgresql://..." oder
        "postgres://..." heraus. SQLAlchemy braucht den Treiber im Namen:
        "postgresql+psycopg://...". Das ergänzen wir hier automatisch."""
        if url is None:
            return url
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url.removeprefix(prefix)
        return url

settings = Settings()
