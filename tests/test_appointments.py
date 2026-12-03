# Tests für die Buchung (/appointments) – inklusive Schutz vor Doppelbuchungen.
# Jeder Test startet mit leeren Tabellen (siehe conftest.py).
# Nur ausgedachte Testdaten – nie echte Patientendaten!
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import select

from app.models import Appointment, AppointmentStatus, Slot, SlotStatus

# Morgen um 9:00 Uhr UTC – Ausgangspunkt für alle Slots in diesen Tests
TOMORROW_9 = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
    hour=9, minute=0, second=0, microsecond=0
)


@pytest.fixture
def doctor(client, cardiology):
    return client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]}
    ).json()


def make_patient(client, insurance_number="A123456789", last_name="Muster"):
    response = client.post(
        "/patients",
        json={
            "first_name": "Max",
            "last_name": last_name,
            "birth_date": "1980-05-17",
            "insurance_number": insurance_number,
            "email": "max.muster@example.com",
            "phone": "0170 1234567",
        },
    )
    assert response.status_code == 201
    return response.json()


def make_slot(client, doctor_id, start_min=0):
    """Legt einen 30-Minuten-Slot an (Minuten ab morgen 9:00)."""
    start = TOMORROW_9 + timedelta(minutes=start_min)
    response = client.post(
        "/slots",
        json={
            "doctor_id": doctor_id,
            "start_time": start.isoformat(),
            "end_time": (start + timedelta(minutes=30)).isoformat(),
        },
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture
def patient(client):
    return make_patient(client)


@pytest.fixture
def slot(client, doctor):
    return make_slot(client, doctor["id"])


def book(client, patient_id, slot_id):
    return client.post("/appointments", json={"patient_id": patient_id, "slot_id": slot_id})


# --- Buchen ----------------------------------------------------------------

def test_book_appointment(client, patient, slot):
    response = book(client, patient["id"], slot["id"])
    assert response.status_code == 201
    appointment = response.json()
    assert appointment["patient_id"] == patient["id"]
    assert appointment["slot_id"] == slot["id"]
    assert appointment["status"] == "scheduled"

    # Der Slot ist jetzt belegt
    assert client.get(f"/slots/{slot['id']}").json()["status"] == "booked"


def test_booked_slot_disappears_from_free_slots(client, patient, slot):
    book(client, patient["id"], slot["id"])
    free = client.get("/slots", params={"status": "available"}).json()
    assert free == []


def test_book_unknown_patient_gives_404(client, slot):
    assert book(client, 999, slot["id"]).status_code == 404


def test_book_unknown_slot_gives_404(client, patient):
    assert book(client, patient["id"], 999).status_code == 404


def test_book_same_slot_twice_gives_409(client, patient, slot):
    other = make_patient(client, insurance_number="B987654321")
    assert book(client, patient["id"], slot["id"]).status_code == 201
    assert book(client, other["id"], slot["id"]).status_code == 409


def test_book_cancelled_slot_gives_409(client, session, patient, slot):
    db_slot = session.get(Slot, slot["id"])
    db_slot.status = SlotStatus.CANCELLED
    session.add(db_slot)
    session.commit()
    assert book(client, patient["id"], slot["id"]).status_code == 409


def test_book_slot_in_past_gives_409(client, session, patient, doctor):
    # Über die API kann man keine Slots in der Vergangenheit anlegen -> direkt in die DB
    start = datetime.now(timezone.utc) - timedelta(days=1)
    past = Slot(doctor_id=doctor["id"], start_time=start, end_time=start + timedelta(minutes=30))
    session.add(past)
    session.commit()
    assert book(client, patient["id"], past.id).status_code == 409


# --- ⭐ Gleichzeitige Buchungen --------------------------------------------

@contextmanager
def slow_commits():
    """Macht innerhalb des with-Blocks jedes Speichern (commit) 0,3 Sekunden langsamer.

    Warum? Zwischen "Slot ist frei?" und "Termin speichern" liegen normalerweise
    nur Millisekunden. Gleichzeitige Anfragen würden sich in diesem winzigen
    Zeitfenster kaum treffen – der Test wäre auch OHNE Schutz grün (ausprobiert!).
    Mit der Verzögerung prallen sie garantiert aufeinander."""
    def wait_a_bit(_session):
        time.sleep(0.3)

    event.listen(Session, "before_commit", wait_a_bit)
    try:
        yield
    finally:
        event.remove(Session, "before_commit", wait_a_bit)


def test_concurrent_bookings_only_one_wins(client, session, slot):
    """10 Patienten versuchen GLEICHZEITIG, denselben Slot zu buchen.
    Genau einer darf ihn bekommen, die anderen 9 bekommen 409."""
    patients = [make_patient(client, insurance_number=f"P{i:09d}") for i in range(10)]

    # Barrier = Startlinie: Alle Threads warten, bis alle 10 bereit sind,
    # und rennen dann im selben Moment los.
    start_line = threading.Barrier(len(patients))

    def try_to_book(patient):
        start_line.wait()
        return book(client, patient["id"], slot["id"]).status_code

    with slow_commits(), ThreadPoolExecutor(max_workers=len(patients)) as pool:
        status_codes = list(pool.map(try_to_book, patients))

    assert sorted(status_codes) == [201] + [409] * 9

    # Auch in der Datenbank: genau EIN Termin für diesen Slot
    appointments = session.exec(select(Appointment).where(Appointment.slot_id == slot["id"])).all()
    assert len(appointments) == 1


# --- Termine lesen ---------------------------------------------------------

def test_get_appointment(client, patient, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    response = client.get(f"/appointments/{appointment['id']}")
    assert response.status_code == 200
    assert response.json() == appointment


def test_get_unknown_appointment_gives_404(client):
    assert client.get("/appointments/999").status_code == 404


def test_list_appointments_of_patient_sorted_by_time(client, patient, doctor):
    other = make_patient(client, insurance_number="B987654321")
    late = make_slot(client, doctor["id"], 60)   # 10:00
    early = make_slot(client, doctor["id"], 0)   # 9:00
    other_slot = make_slot(client, doctor["id"], 30)
    book(client, patient["id"], late["id"])
    book(client, patient["id"], early["id"])
    book(client, other["id"], other_slot["id"])

    mine = client.get("/appointments", params={"patient_id": patient["id"]}).json()
    assert [a["slot_id"] for a in mine] == [early["id"], late["id"]]


# --- Schritt 7: Stornieren -------------------------------------------------

def cancel(client, appointment_id):
    return client.post(f"/appointments/{appointment_id}/cancel")


def test_cancel_appointment(client, patient, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    response = cancel(client, appointment["id"])
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    # Der Slot ist wieder frei und taucht bei den freien Terminen auf
    assert client.get(f"/slots/{slot['id']}").json()["status"] == "available"
    assert [s["id"] for s in client.get("/slots", params={"status": "available"}).json()] == [slot["id"]]


def test_cancelled_slot_can_be_booked_again(client, patient, slot):
    """Das hat der partielle Unique-Index möglich gemacht."""
    first = book(client, patient["id"], slot["id"]).json()
    cancel(client, first["id"])

    other = make_patient(client, insurance_number="B987654321")
    response = book(client, other["id"], slot["id"])
    assert response.status_code == 201
    # Der stornierte Termin bleibt als Verlauf erhalten
    assert client.get(f"/appointments/{first['id']}").json()["status"] == "cancelled"


def test_cancel_twice_gives_409(client, patient, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    assert cancel(client, appointment["id"]).status_code == 200
    assert cancel(client, appointment["id"]).status_code == 409


def test_cancel_unknown_appointment_gives_404(client):
    assert cancel(client, 999).status_code == 404


def make_past_appointment(session, patient_id, doctor_id):
    """Termin von gestern direkt in die DB schreiben (per API nicht möglich)."""
    start = datetime.now(timezone.utc) - timedelta(days=1)
    past = Slot(
        doctor_id=doctor_id, start_time=start, end_time=start + timedelta(minutes=30),
        status=SlotStatus.BOOKED,
    )
    session.add(past)
    session.commit()
    appointment = Appointment(patient_id=patient_id, slot_id=past.id)
    session.add(appointment)
    session.commit()
    return appointment.id


def test_cancel_past_appointment_gives_409(client, session, patient, doctor):
    appointment_id = make_past_appointment(session, patient["id"], doctor["id"])
    assert cancel(client, appointment_id).status_code == 409


# --- Schritt 7: Umbuchen ---------------------------------------------------

def reschedule(client, appointment_id, slot_id):
    return client.post(f"/appointments/{appointment_id}/reschedule", json={"slot_id": slot_id})


def slot_status(client, slot_id):
    return client.get(f"/slots/{slot_id}").json()["status"]


def test_reschedule_appointment(client, patient, doctor, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    new_slot = make_slot(client, doctor["id"], 60)

    response = reschedule(client, appointment["id"], new_slot["id"])
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == appointment["id"]  # derselbe Termin, nur neuer Slot
    assert data["slot_id"] == new_slot["id"]
    assert data["status"] == "scheduled"
    assert slot_status(client, slot["id"]) == "available"  # alter Slot wieder frei
    assert slot_status(client, new_slot["id"]) == "booked"


def test_reschedule_to_booked_slot_gives_409_and_changes_nothing(client, patient, doctor, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    other = make_patient(client, insurance_number="B987654321")
    taken = make_slot(client, doctor["id"], 60)
    book(client, other["id"], taken["id"])

    assert reschedule(client, appointment["id"], taken["id"]).status_code == 409
    # Alles wie vorher: Termin im alten Slot, alter Slot weiter belegt
    assert client.get(f"/appointments/{appointment['id']}").json()["slot_id"] == slot["id"]
    assert slot_status(client, slot["id"]) == "booked"


def test_reschedule_to_unknown_slot_gives_404(client, patient, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    assert reschedule(client, appointment["id"], 999).status_code == 404


def test_reschedule_to_same_slot_gives_422(client, patient, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    assert reschedule(client, appointment["id"], slot["id"]).status_code == 422


def test_reschedule_cancelled_appointment_gives_409(client, patient, doctor, slot):
    appointment = book(client, patient["id"], slot["id"]).json()
    cancel(client, appointment["id"])
    new_slot = make_slot(client, doctor["id"], 60)
    assert reschedule(client, appointment["id"], new_slot["id"]).status_code == 409


def test_reschedule_past_appointment_gives_409(client, session, patient, doctor):
    appointment_id = make_past_appointment(session, patient["id"], doctor["id"])
    new_slot = make_slot(client, doctor["id"], 60)
    assert reschedule(client, appointment_id, new_slot["id"]).status_code == 409


def test_concurrent_reschedules_to_same_slot_only_one_wins(client, session, doctor):
    """10 Patienten mit je einem Termin wollen GLEICHZEITIG auf denselben Slot umbuchen."""
    target = make_slot(client, doctor["id"], 24 * 60)  # übermorgen 9:00
    appointments = []
    for i in range(10):
        p = make_patient(client, insurance_number=f"P{i:09d}")
        s = make_slot(client, doctor["id"], i * 30)
        appointments.append(book(client, p["id"], s["id"]).json())

    start_line = threading.Barrier(len(appointments))

    def try_to_reschedule(appointment):
        start_line.wait()
        return reschedule(client, appointment["id"], target["id"]).status_code

    with slow_commits(), ThreadPoolExecutor(max_workers=len(appointments)) as pool:
        status_codes = list(pool.map(try_to_reschedule, appointments))

    assert sorted(status_codes) == [200] + [409] * 9
    active = session.exec(
        select(Appointment).where(
            Appointment.slot_id == target["id"], Appointment.status != AppointmentStatus.CANCELLED
        )
    ).all()
    assert len(active) == 1


# --- Schritt 7: Die Regel in der Datenbank selbst --------------------------

def test_database_allows_only_one_active_appointment_per_slot(client, session, patient, slot):
    """Prüft den partiellen Unique-Index direkt – ohne API.
    Erlaubt: beliebig viele STORNIERTE Termine + höchstens EIN aktiver pro Slot."""
    session.add(Appointment(patient_id=patient["id"], slot_id=slot["id"], status=AppointmentStatus.CANCELLED))
    session.add(Appointment(patient_id=patient["id"], slot_id=slot["id"], status=AppointmentStatus.CANCELLED))
    session.add(Appointment(patient_id=patient["id"], slot_id=slot["id"]))
    session.commit()  # ok

    session.add(Appointment(patient_id=patient["id"], slot_id=slot["id"]))  # zweiter aktiver
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
