# Tests für das Testdaten-Skript (Schritt 9).
# Läuft gegen die Test-Datenbank – die echte DB wird nicht angefasst.
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlmodel import select

from app.models import Appointment, Slot, SlotStatus, User, UserRole
from app.seed import DEMO_PASSWORD, DOCTORS, PATIENTS, SeedError, email_for, next_workdays, reset, seed

BERLIN = ZoneInfo("Europe/Berlin")


def login(client, email, password):
    return client.post("/auth/token", data={"username": email, "password": password})


def test_seed_creates_demo_data(client, session):
    counts = seed(session)
    assert counts == {
        "Fachgebiete": 6, "Ärzte": 8, "Patienten": 5,
        "Slots": 8 * 5 * 6,  # 8 Ärzte × 5 Werktage × 6 Slots (9–12 Uhr, 30 Min.)
        "Termine": 5,
    }
    # Die Daten sind über die API sichtbar
    assert len(client.get("/doctors").json()) == 8


def test_demo_accounts_can_log_in(client, session):
    seed(session)
    for first, last, *_ in [DOCTORS[0], PATIENTS[0]]:
        assert login(client, email_for(first, last), DEMO_PASSWORD).status_code == 200


def test_seeded_patient_sees_own_appointment(client, session):
    seed(session)
    token = login(client, email_for(*PATIENTS[0][:2]), DEMO_PASSWORD).json()["access_token"]
    mine = client.get("/appointments", headers={"Authorization": f"Bearer {token}"}).json()
    assert len(mine) == 1


def test_seeded_slots_are_in_office_hours_on_workdays(session):
    seed(session)
    now = datetime.now(timezone.utc)
    for slot in session.exec(select(Slot)).all():
        local = slot.start_time.astimezone(BERLIN)
        assert slot.start_time > now
        assert local.weekday() < 5                 # Mo–Fr
        assert 9 <= local.hour < 12                # deutsche Zeit, Sprechstunde


def test_booked_slots_match_appointments(session):
    seed(session)
    booked = {s.id for s in session.exec(select(Slot).where(Slot.status == SlotStatus.BOOKED)).all()}
    with_appointment = {a.slot_id for a in session.exec(select(Appointment)).all()}
    assert booked == with_appointment


def test_seed_refuses_non_empty_database(session):
    seed(session)
    with pytest.raises(SeedError):
        seed(session)


def test_reset_keeps_admin_and_allows_seeding_again(client, session):
    seed(session)
    reset(session)
    users = session.exec(select(User)).all()
    assert [u.role for u in users] == [UserRole.ADMIN]  # nur der Admin aus conftest bleibt
    assert seed(session)["Ärzte"] == 8


def test_next_workdays_skips_weekend():
    friday = date(2027, 1, 8)
    assert next_workdays(friday, 3) == [date(2027, 1, 11), date(2027, 1, 12), date(2027, 1, 13)]


def test_email_for_replaces_umlauts():
    assert email_for("Lea", "Schäfer") == "lea.schaefer@example.com"
    assert email_for("Paul", "Krüger") == "paul.krueger@example.com"
