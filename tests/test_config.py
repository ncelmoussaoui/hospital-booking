# Tests für die Einstellungen (Schritt 12: fit fürs Internet).
import pytest
from pydantic import ValidationError

from app.config import Settings

KEY = "x" * 32


def make_settings(**values):
    # _env_file=None: die lokale .env NICHT lesen, nur die hier übergebenen Werte
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize("given", [
    "postgres://user:pw@db.example.com/hospital",            # so liefern es manche Hoster
    "postgresql://user:pw@db.example.com/hospital",          # so liefert es Neon
    "postgresql+psycopg://user:pw@db.example.com/hospital",  # schon richtig -> bleibt
])
def test_database_url_gets_psycopg_driver(given):
    settings = make_settings(DATABASE_URL=given, JWT_SECRET_KEY=KEY)
    assert settings.DATABASE_URL == "postgresql+psycopg://user:pw@db.example.com/hospital"


def test_url_parameters_are_kept():
    # Neon hängt Parameter für die verschlüsselte Verbindung an – die müssen bleiben
    settings = make_settings(
        DATABASE_URL="postgresql://u:p@ep-x.eu-central-1.aws.neon.tech/neondb?sslmode=require",
        JWT_SECRET_KEY=KEY,
    )
    assert settings.DATABASE_URL.endswith("/neondb?sslmode=require")
    assert settings.DATABASE_URL.startswith("postgresql+psycopg://")


def test_short_jwt_secret_is_rejected():
    # Ein kurzer Schlüssel ist leicht zu erraten -> App soll gar nicht erst starten
    with pytest.raises(ValidationError):
        make_settings(DATABASE_URL="postgresql://u:p@h/db", JWT_SECRET_KEY="zu-kurz")
