# Tests für die Patienten-Endpunkte (/patients).
# Jeder Test startet mit einer leeren Datenbank (siehe conftest.py).
# Nur ausgedachte Testdaten – nie echte Patientendaten!
from datetime import date, datetime, timedelta, timezone

from app.models import Appointment, Slot


def patient_data(**overrides):
    """Gültige Testdaten für einen Patienten; einzelne Felder lassen sich überschreiben."""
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


def make_patient(client, **overrides):
    """Hilfsfunktion: legt einen Patienten an und gibt die Antwort als dict zurück."""
    response = client.post("/patients", json=patient_data(**overrides))
    assert response.status_code == 201
    return response.json()


# --- Anlegen ---------------------------------------------------------------

def test_create_patient(client):
    patient = make_patient(client)
    assert patient["first_name"] == "Max"
    assert patient["birth_date"] == "1980-05-17"
    assert patient["insurance_number"] == "A123456789"
    assert isinstance(patient["id"], int)


def test_create_patient_missing_field_gives_422(client):
    data = patient_data()
    del data["email"]
    assert client.post("/patients", json=data).status_code == 422


def test_create_patient_invalid_email_gives_422(client):
    response = client.post("/patients", json=patient_data(email="keine-email"))
    assert response.status_code == 422


def test_create_patient_birth_date_in_future_gives_422(client):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = client.post("/patients", json=patient_data(birth_date=tomorrow))
    assert response.status_code == 422


def test_create_patient_duplicate_insurance_number_gives_409(client):
    make_patient(client)
    response = client.post("/patients", json=patient_data(first_name="Erika"))
    assert response.status_code == 409


# --- Lesen -----------------------------------------------------------------

def test_list_patients_sorted_by_name(client):
    make_patient(client, last_name="Zimmer", insurance_number="Z1")
    make_patient(client, last_name="Adler", insurance_number="A1")
    names = [p["last_name"] for p in client.get("/patients").json()]
    assert names == ["Adler", "Zimmer"]


def test_get_patient(client):
    patient = make_patient(client)
    response = client.get(f"/patients/{patient['id']}")
    assert response.status_code == 200
    assert response.json() == patient


def test_get_unknown_patient_gives_404(client):
    assert client.get("/patients/999").status_code == 404


# --- Ändern ----------------------------------------------------------------

def test_update_patient(client):
    patient = make_patient(client)
    response = client.patch(f"/patients/{patient['id']}", json={"phone": "030 987654"})
    assert response.status_code == 200
    data = response.json()
    assert data["phone"] == "030 987654"
    assert data["last_name"] == "Muster"  # nicht mitgeschickt -> bleibt gleich


def test_update_patient_keeps_own_insurance_number(client):
    patient = make_patient(client)
    response = client.patch(
        f"/patients/{patient['id']}", json={"insurance_number": patient["insurance_number"]}
    )
    assert response.status_code == 200


def test_update_patient_insurance_number_of_other_gives_409(client):
    make_patient(client, insurance_number="A1")
    other = make_patient(client, insurance_number="B2")
    response = client.patch(f"/patients/{other['id']}", json={"insurance_number": "A1"})
    assert response.status_code == 409


def test_update_patient_field_null_gives_422(client):
    patient = make_patient(client)
    response = client.patch(f"/patients/{patient['id']}", json={"email": None})
    assert response.status_code == 422


def test_update_patient_birth_date_in_future_gives_422(client):
    patient = make_patient(client)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    response = client.patch(f"/patients/{patient['id']}", json={"birth_date": tomorrow})
    assert response.status_code == 422


def test_update_unknown_patient_gives_404(client):
    assert client.patch("/patients/999", json={"phone": "0170 1234567"}).status_code == 404


# --- Löschen ---------------------------------------------------------------

def test_delete_patient(client):
    patient = make_patient(client)
    assert client.delete(f"/patients/{patient['id']}").status_code == 204
    assert client.get(f"/patients/{patient['id']}").status_code == 404


def test_delete_patient_with_appointment_gives_409(client, session, cardiology):
    patient = make_patient(client)
    doctor = client.post(
        "/doctors",
        json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]},
    ).json()
    # Slot- und Buchungs-Endpunkte gibt es erst in Schritt 5/6 -> direkt in die DB schreiben
    start = datetime(2027, 1, 4, 9, 0, tzinfo=timezone.utc)
    slot = Slot(doctor_id=doctor["id"], start_time=start, end_time=start + timedelta(minutes=30))
    session.add(slot)
    session.commit()
    session.add(Appointment(patient_id=patient["id"], slot_id=slot.id))
    session.commit()

    response = client.delete(f"/patients/{patient['id']}")
    assert response.status_code == 409
