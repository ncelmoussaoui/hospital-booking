# Tests für CORS (Schritt 14): Darf das Frontend im Browser die API aufrufen?
# Der Browser schickt bei Anfragen von einer anderen Adresse den Header "Origin" mit
# und lässt die Antwort nur durch, wenn "Access-Control-Allow-Origin" passt.
import pytest

from app.config import Settings

FRONTEND = "http://localhost:5173"


def test_frontend_may_read_public_data(anon_client):
    response = anon_client.get("/specialties", headers={"Origin": FRONTEND})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND


def test_preflight_for_login_header_is_allowed(anon_client):
    # Vor einem POST mit "Authorization"-Header fragt der Browser erst per OPTIONS nach
    response = anon_client.options(
        "/appointments",
        headers={
            "Origin": FRONTEND,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND
    allowed = response.headers["access-control-allow-headers"].lower()
    assert "authorization" in allowed and "content-type" in allowed


def test_foreign_website_gets_no_permission(anon_client):
    # Eine fremde Seite bekommt keine Erlaubnis -> der Browser blockiert die Antwort
    response = anon_client.get("/specialties", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("given, expected", [
    ("http://localhost:5173", ["http://localhost:5173"]),
    (" https://a.example.com/ , https://b.example.com ",
     ["https://a.example.com", "https://b.example.com"]),
    ("", []),
])
def test_cors_origins_are_split_and_cleaned(given, expected):
    settings = Settings(_env_file=None, DATABASE_URL="postgresql://u:p@h/db",
                        JWT_SECRET_KEY="x" * 32, CORS_ORIGINS=given)
    assert settings.cors_origins == expected
