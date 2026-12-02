# Tests für die Arzt-Endpunkte (/doctors).
# Jeder Test startet mit einer leeren Datenbank (siehe conftest.py).
from datetime import datetime, timedelta, timezone

from app.models import Slot


def make_doctor(client, specialty_id, first="Anna", last="Herz"):
    """Hilfsfunktion: legt einen Arzt an und gibt die Antwort als dict zurück."""
    response = client.post(
        "/doctors",
        json={"first_name": first, "last_name": last, "specialty_id": specialty_id},
    )
    assert response.status_code == 201
    return response.json()


def test_create_doctor(client, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    assert doctor["first_name"] == "Anna"
    assert doctor["last_name"] == "Herz"
    assert doctor["specialty_id"] == cardiology["id"]
    assert isinstance(doctor["id"], int)


def test_create_doctor_unknown_specialty_gives_404(client):
    response = client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": 999}
    )
    assert response.status_code == 404


def test_create_doctor_missing_field_gives_422(client, cardiology):
    response = client.post(
        "/doctors", json={"first_name": "Anna", "specialty_id": cardiology["id"]}
    )
    assert response.status_code == 422


def test_list_doctors_with_specialty_filter(client, cardiology):
    neuro = client.post("/specialties", json={"name": "Neurologie"}).json()
    make_doctor(client, cardiology["id"], "Anna", "Herz")
    make_doctor(client, neuro["id"], "Ben", "Nerv")

    all_doctors = client.get("/doctors").json()
    assert len(all_doctors) == 2

    filtered = client.get(f"/doctors?specialty_id={neuro['id']}").json()
    assert [d["last_name"] for d in filtered] == ["Nerv"]


def test_get_doctor(client, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    response = client.get(f"/doctors/{doctor['id']}")
    assert response.status_code == 200
    assert response.json() == doctor


def test_get_unknown_doctor_gives_404(client):
    assert client.get("/doctors/999").status_code == 404


def test_update_doctor(client, cardiology):
    neuro = client.post("/specialties", json={"name": "Neurologie"}).json()
    doctor = make_doctor(client, cardiology["id"])
    response = client.patch(
        f"/doctors/{doctor['id']}", json={"last_name": "Hirn", "specialty_id": neuro["id"]}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["last_name"] == "Hirn"
    assert data["first_name"] == "Anna"  # nicht mitgeschickt -> bleibt gleich
    assert data["specialty_id"] == neuro["id"]


def test_update_doctor_unknown_specialty_gives_404(client, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    response = client.patch(f"/doctors/{doctor['id']}", json={"specialty_id": 999})
    assert response.status_code == 404


def test_update_doctor_specialty_null_gives_422(client, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    response = client.patch(f"/doctors/{doctor['id']}", json={"specialty_id": None})
    assert response.status_code == 422


def test_delete_doctor(client, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    assert client.delete(f"/doctors/{doctor['id']}").status_code == 204
    assert client.get(f"/doctors/{doctor['id']}").status_code == 404


def test_delete_doctor_with_slots_gives_409(client, session, cardiology):
    doctor = make_doctor(client, cardiology["id"])
    # Slot-Endpunkte gibt es erst in Schritt 5 -> Slot direkt in die DB schreiben
    # SQLModel verlangt Zeitangaben MIT Zeitzone (tzinfo), sonst ValueError
    start = datetime(2027, 1, 4, 9, 0, tzinfo=timezone.utc)
    session.add(Slot(doctor_id=doctor["id"], start_time=start, end_time=start + timedelta(minutes=30)))
    session.commit()

    response = client.delete(f"/doctors/{doctor['id']}")
    assert response.status_code == 409
