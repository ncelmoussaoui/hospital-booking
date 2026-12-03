# Tests für Login, Konten und Berechtigungen (Schritt 8).
# Nur ausgedachte Testdaten – nie echte Patientendaten!
#
# Fixtures aus conftest.py:
#   client      -> als Admin eingeloggt
#   anon_client -> nicht eingeloggt
#   login_as    -> Konto mit Rolle anlegen, Login-Header zurückgeben
from datetime import datetime, timedelta, timezone

import pytest
from sqlmodel import select

from app.models import User, UserRole
from app.security import create_access_token
from tests.conftest import TEST_PASSWORD

TOMORROW_9 = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
    hour=9, minute=0, second=0, microsecond=0
)


def registration(**overrides):
    data = {
        "first_name": "Max",
        "last_name": "Muster",
        "birth_date": "1980-05-17",
        "insurance_number": "A123456789",
        "email": "max.muster@example.com",
        "phone": "0170 1234567",
        "password": "sicher-123",
    }
    data.update(overrides)
    return data


def login(client, email, password):
    # Login ist ein FORMULAR (data=), kein JSON – so will es der OAuth2-Standard
    return client.post("/auth/token", data={"username": email, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


# --- Registrieren ----------------------------------------------------------

def test_register_patient(anon_client):
    response = anon_client.post("/auth/register", json=registration())
    assert response.status_code == 201
    user = response.json()
    assert user["role"] == "patient"
    assert user["email"] == "max.muster@example.com"
    assert isinstance(user["patient_id"], int)
    assert "password" not in user and "hashed_password" not in user


def test_password_is_stored_hashed(anon_client, session):
    anon_client.post("/auth/register", json=registration())
    user = session.exec(select(User)).all()[-1]
    assert user.hashed_password != "sicher-123"
    assert user.hashed_password.startswith("$argon2")


def test_register_email_is_case_insensitive(anon_client):
    assert anon_client.post("/auth/register", json=registration(email="Max@Example.com")).status_code == 201
    response = anon_client.post(
        "/auth/register", json=registration(email="max@example.com", insurance_number="B1")
    )
    assert response.status_code == 409


def test_register_duplicate_insurance_number_gives_409(anon_client):
    anon_client.post("/auth/register", json=registration())
    response = anon_client.post("/auth/register", json=registration(email="other@example.com"))
    assert response.status_code == 409


def test_register_short_password_gives_422(anon_client):
    assert anon_client.post("/auth/register", json=registration(password="kurz")).status_code == 422


# --- Login -----------------------------------------------------------------

def test_login_and_me(anon_client):
    anon_client.post("/auth/register", json=registration())
    response = login(anon_client, "max.muster@example.com", "sicher-123")
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert response.json()["token_type"] == "bearer"

    me = anon_client.get("/auth/me", headers=bearer(token))
    assert me.status_code == 200
    assert me.json()["email"] == "max.muster@example.com"


def test_login_wrong_password_gives_401(anon_client):
    anon_client.post("/auth/register", json=registration())
    assert login(anon_client, "max.muster@example.com", "falsch-123").status_code == 401


def test_login_unknown_email_gives_same_401(anon_client):
    anon_client.post("/auth/register", json=registration())
    wrong_password = login(anon_client, "max.muster@example.com", "falsch-123").json()
    unknown_email = login(anon_client, "gibts@nicht.de", "falsch-123").json()
    # Gleiche Meldung: Angreifer sollen nicht erfahren, welche E-Mails es gibt
    assert wrong_password == unknown_email


def test_admin_from_conftest_can_log_in(anon_client):
    assert login(anon_client, "admin@example.com", TEST_PASSWORD).status_code == 200


# --- Tokens ----------------------------------------------------------------

def test_me_without_token_gives_401(anon_client):
    assert anon_client.get("/auth/me").status_code == 401


def test_forged_token_gives_401(anon_client):
    assert anon_client.get("/auth/me", headers=bearer("das.ist.gefaelscht")).status_code == 401


def test_expired_token_gives_401(anon_client, session):
    admin = session.exec(select(User).where(User.email == "admin@example.com")).one()
    expired = create_access_token(admin.id, expires_in=timedelta(minutes=-1))
    assert anon_client.get("/auth/me", headers=bearer(expired)).status_code == 401


def test_token_of_deleted_user_gives_401(client, anon_client):
    user = anon_client.post("/auth/register", json=registration()).json()
    token = login(anon_client, "max.muster@example.com", "sicher-123").json()["access_token"]
    assert client.delete(f"/patients/{user['patient_id']}").status_code == 204  # löscht auch das Konto
    assert anon_client.get("/auth/me", headers=bearer(token)).status_code == 401


# --- Konten anlegen (nur Admin) --------------------------------------------

def test_admin_creates_doctor_account(client, anon_client, cardiology):
    doctor = client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]}
    ).json()
    response = client.post(
        "/auth/users",
        json={"email": "dr.herz@example.com", "password": "arzt-1234", "role": "doctor", "doctor_id": doctor["id"]},
    )
    assert response.status_code == 201
    assert response.json()["doctor_id"] == doctor["id"]
    assert login(anon_client, "dr.herz@example.com", "arzt-1234").status_code == 200


def test_doctor_account_needs_doctor_id(client):
    response = client.post(
        "/auth/users", json={"email": "dr@example.com", "password": "arzt-1234", "role": "doctor"}
    )
    assert response.status_code == 422


def test_second_account_for_same_doctor_gives_409(client, cardiology):
    doctor = client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]}
    ).json()
    body = {"password": "arzt-1234", "role": "doctor", "doctor_id": doctor["id"]}
    assert client.post("/auth/users", json=body | {"email": "a@example.com"}).status_code == 201
    assert client.post("/auth/users", json=body | {"email": "b@example.com"}).status_code == 409


def test_patient_cannot_create_accounts(client, login_as):
    headers = login_as(UserRole.PATIENT)
    body = {"email": "boss@example.com", "password": "admin-1234", "role": "admin"}
    assert client.post("/auth/users", json=body, headers=headers).status_code == 403


# --- Öffentlich vs. geschützt ----------------------------------------------

def test_public_endpoints_work_without_login(anon_client):
    assert anon_client.get("/specialties").status_code == 200
    assert anon_client.get("/doctors").status_code == 200
    assert anon_client.get("/slots").status_code == 200


@pytest.mark.parametrize(
    "method, url",
    [
        ("post", "/specialties"),
        ("post", "/doctors"),
        ("get", "/patients"),
        ("post", "/slots"),
        ("get", "/appointments"),
        ("post", "/appointments"),
    ],
)
def test_protected_endpoints_without_login_give_401(anon_client, method, url):
    assert getattr(anon_client, method)(url).status_code == 401


def test_patient_cannot_change_master_data(client, login_as):
    headers = login_as(UserRole.PATIENT)
    assert client.post("/specialties", json={"name": "Neurologie"}, headers=headers).status_code == 403
    assert client.get("/patients", headers=headers).status_code == 403


# --- Szenario: zwei Patienten, zwei Ärzte ----------------------------------

@pytest.fixture
def world(client, cardiology, login_as):
    """Zwei Ärzte (mit Konten), zwei Patienten (mit Konten), je ein Termin."""
    def doctor(last):
        return client.post(
            "/doctors", json={"first_name": "Dr", "last_name": last, "specialty_id": cardiology["id"]}
        ).json()

    def patient(last, number):
        return client.post(
            "/patients",
            json={
                "first_name": "P", "last_name": last, "birth_date": "1990-01-01",
                "insurance_number": number, "email": f"{last}@example.com", "phone": "0170 1111111",
            },
        ).json()

    def slot(doctor_id, minutes):
        start = TOMORROW_9 + timedelta(minutes=minutes)
        return client.post(
            "/slots",
            json={"doctor_id": doctor_id, "start_time": start.isoformat(),
                  "end_time": (start + timedelta(minutes=30)).isoformat()},
        ).json()

    herz, nerv = doctor("Herz"), doctor("Nerv")
    alice, bob = patient("Alice", "A1"), patient("Bob", "B1")
    slot_herz, slot_nerv, free_slot = slot(herz["id"], 0), slot(nerv["id"], 0), slot(herz["id"], 60)
    appt_alice = client.post("/appointments", json={"patient_id": alice["id"], "slot_id": slot_herz["id"]}).json()
    appt_bob = client.post("/appointments", json={"patient_id": bob["id"], "slot_id": slot_nerv["id"]}).json()
    return {
        "herz": herz, "nerv": nerv, "alice": alice, "bob": bob,
        "free_slot": free_slot, "appt_alice": appt_alice, "appt_bob": appt_bob,
        "as_alice": login_as(UserRole.PATIENT, patient_id=alice["id"]),
        "as_herz": login_as(UserRole.DOCTOR, doctor_id=herz["id"]),
    }


def test_patient_sees_only_own_appointments(client, world):
    mine = client.get("/appointments", headers=world["as_alice"]).json()
    assert [a["id"] for a in mine] == [world["appt_alice"]["id"]]
    # Auch mit Filter auf einen anderen Patienten: trotzdem nur die eigenen
    sneaky = client.get("/appointments", params={"patient_id": world["bob"]["id"]}, headers=world["as_alice"])
    assert sneaky.json() == []


def test_patient_cannot_read_or_cancel_foreign_appointment(client, world):
    bobs = world["appt_bob"]["id"]
    assert client.get(f"/appointments/{bobs}", headers=world["as_alice"]).status_code == 403
    assert client.post(f"/appointments/{bobs}/cancel", headers=world["as_alice"]).status_code == 403
    reschedule = client.post(
        f"/appointments/{bobs}/reschedule", json={"slot_id": world["free_slot"]["id"]}, headers=world["as_alice"]
    )
    assert reschedule.status_code == 403


def test_patient_can_cancel_own_appointment(client, world):
    alices = world["appt_alice"]["id"]
    assert client.post(f"/appointments/{alices}/cancel", headers=world["as_alice"]).status_code == 200


def test_patient_books_only_for_self(client, world):
    free = world["free_slot"]["id"]
    for_bob = {"patient_id": world["bob"]["id"], "slot_id": free}
    assert client.post("/appointments", json=for_bob, headers=world["as_alice"]).status_code == 403
    for_self = {"patient_id": world["alice"]["id"], "slot_id": free}
    assert client.post("/appointments", json=for_self, headers=world["as_alice"]).status_code == 201


def test_patient_sees_only_own_patient_data(client, world):
    assert client.get(f"/patients/{world['alice']['id']}", headers=world["as_alice"]).status_code == 200
    assert client.get(f"/patients/{world['bob']['id']}", headers=world["as_alice"]).status_code == 403
    change_bob = client.patch(f"/patients/{world['bob']['id']}", json={"phone": "0170 9999999"}, headers=world["as_alice"])
    assert change_bob.status_code == 403
    change_self = client.patch(f"/patients/{world['alice']['id']}", json={"phone": "0170 9999999"}, headers=world["as_alice"])
    assert change_self.status_code == 200


def test_doctor_sees_only_own_patients_and_appointments(client, world):
    patients = client.get("/patients", headers=world["as_herz"]).json()
    assert [p["id"] for p in patients] == [world["alice"]["id"]]  # Bob ist bei Dr. Nerv
    assert client.get(f"/patients/{world['bob']['id']}", headers=world["as_herz"]).status_code == 403

    appointments = client.get("/appointments", headers=world["as_herz"]).json()
    assert [a["id"] for a in appointments] == [world["appt_alice"]["id"]]
    assert client.get(f"/appointments/{world['appt_bob']['id']}", headers=world["as_herz"]).status_code == 403


def test_doctor_can_cancel_appointment_in_own_slot_but_not_book(client, world):
    alices = world["appt_alice"]["id"]
    assert client.post(f"/appointments/{alices}/cancel", headers=world["as_herz"]).status_code == 200
    booking = {"patient_id": world["alice"]["id"], "slot_id": world["free_slot"]["id"]}
    assert client.post("/appointments", json=booking, headers=world["as_herz"]).status_code == 403


def test_doctor_manages_only_own_slots(client, world):
    start = TOMORROW_9 + timedelta(days=2)
    body = {"start_time": start.isoformat(), "end_time": (start + timedelta(minutes=30)).isoformat()}
    own = client.post("/slots", json=body | {"doctor_id": world["herz"]["id"]}, headers=world["as_herz"])
    assert own.status_code == 201
    foreign = client.post("/slots", json=body | {"doctor_id": world["nerv"]["id"]}, headers=world["as_herz"])
    assert foreign.status_code == 403
    assert client.delete(f"/slots/{own.json()['id']}", headers=world["as_herz"]).status_code == 204
