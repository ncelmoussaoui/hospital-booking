# Tests für die strengeren Prüfungen und die zentrale Fehlerbehandlung (Schritt 9).
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.main import app


def patient_data(**overrides):
    data = {
        "first_name": "Max",
        "last_name": "Muster",
        "birth_date": "1980-05-17",
        "insurance_number": "A123456789",
        "email": "max.muster@example.com",
        "phone": "0170 1234567",
    }
    data.update(overrides)
    return data


# --- Validierung -----------------------------------------------------------

def test_whitespace_is_trimmed(client):
    response = client.post("/patients", json=patient_data(first_name="  Max  "))
    assert response.json()["first_name"] == "Max"
    specialty = client.post("/specialties", json={"name": "  Neurologie "}).json()
    assert specialty["name"] == "Neurologie"


@pytest.mark.parametrize("url, body", [
    ("/patients", patient_data(last_name="   ")),
    ("/specialties", {"name": "   "}),
])
def test_only_whitespace_gives_422(client, url, body):
    assert client.post(url, json=body).status_code == 422


def test_birth_date_before_1900_gives_422(client):
    assert client.post("/patients", json=patient_data(birth_date="1899-12-31")).status_code == 422


@pytest.mark.parametrize("phone", ["0170 1234567", "+49 (30) 123-456", "030/123456"])
def test_valid_phone_numbers(client, phone):
    assert client.post("/patients", json=patient_data(phone=phone)).status_code == 201


@pytest.mark.parametrize("phone", ["abc", "1234", "0170 12a4567"])
def test_invalid_phone_numbers_give_422(client, phone):
    assert client.post("/patients", json=patient_data(phone=phone)).status_code == 422


def test_insurance_number_is_normalized(client):
    created = client.post("/patients", json=patient_data(insurance_number="a 123 456 789")).json()
    assert created["insurance_number"] == "A123456789"
    # Dieselbe Nummer anders geschrieben ist ein Duplikat
    duplicate = client.post("/patients", json=patient_data(insurance_number="A123456789", email="x@example.com"))
    assert duplicate.status_code == 409


def test_insurance_number_with_special_characters_gives_422(client):
    assert client.post("/patients", json=patient_data(insurance_number="A12-3")).status_code == 422


@pytest.mark.parametrize("minutes", [3, 9 * 60])
def test_slot_too_short_or_too_long_gives_422(client, cardiology, minutes):
    doctor = client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]}
    ).json()
    start = datetime.now(timezone.utc) + timedelta(days=1)
    response = client.post("/slots", json={
        "doctor_id": doctor["id"],
        "start_time": start.isoformat(),
        "end_time": (start + timedelta(minutes=minutes)).isoformat(),
    })
    assert response.status_code == 422


# --- Zentrale Fehlerbehandlung ---------------------------------------------

@pytest.fixture
def broken_routes():
    """Hängt vorübergehend zwei kaputte Endpunkte an die App und entfernt sie danach."""
    @app.get("/test-only/crash")
    def crash():
        raise RuntimeError("geheimes Detail aus dem Code")

    @app.get("/test-only/db-conflict")
    def db_conflict():
        raise IntegrityError("INSERT ...", {}, Exception("unique violation"))

    yield
    app.router.routes = [r for r in app.router.routes if not getattr(r, "path", "").startswith("/test-only")]


def test_unexpected_error_gives_500_json_without_details(client, broken_routes):
    # raise_server_exceptions=False: Fehler nicht im Test hochwerfen, sondern
    # die Antwort zeigen, die ein echter Client bekäme
    with TestClient(app, raise_server_exceptions=False) as raw:
        response = raw.get("/test-only/crash")
    assert response.status_code == 500
    assert response.json() == {"detail": "Interner Serverfehler"}
    assert "geheim" not in response.text  # keine Interna in der Antwort


def test_unhandled_integrity_error_gives_409(client, broken_routes):
    with TestClient(app, raise_server_exceptions=False) as raw:
        response = raw.get("/test-only/db-conflict")
    assert response.status_code == 409
    assert response.json() == {"detail": "Konflikt mit vorhandenen Daten"}
