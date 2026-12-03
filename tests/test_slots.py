# Tests für die Termin-Slot-Endpunkte (/slots).
# Jeder Test startet mit einer leeren Datenbank (siehe conftest.py).
#
# Zeiten: Wir rechnen immer ab "morgen", damit die Tests auch in Zukunft
# funktionieren (Slots in der Vergangenheit sind verboten).
from datetime import datetime, timedelta, timezone

import pytest

from app.models import Appointment, Slot, SlotStatus

# Morgen um 9:00 Uhr UTC – Ausgangspunkt für alle Slots in diesen Tests
TOMORROW_9 = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
    hour=9, minute=0, second=0, microsecond=0
)


def at(minutes):
    """Zeitpunkt X Minuten nach morgen 9:00 Uhr, als Text für JSON."""
    return (TOMORROW_9 + timedelta(minutes=minutes)).isoformat()


def as_time(text):
    """Text aus der API-Antwort wieder in ein datetime verwandeln (zum Vergleichen)."""
    return datetime.fromisoformat(text)


@pytest.fixture
def doctor(client, cardiology):
    """Ein fertig angelegter Arzt."""
    return client.post(
        "/doctors", json={"first_name": "Anna", "last_name": "Herz", "specialty_id": cardiology["id"]}
    ).json()


def make_slot(client, doctor_id, start_min=0, end_min=30):
    """Hilfsfunktion: legt einen Slot an (Minuten ab morgen 9:00) und gibt ihn als dict zurück."""
    response = client.post(
        "/slots", json={"doctor_id": doctor_id, "start_time": at(start_min), "end_time": at(end_min)}
    )
    assert response.status_code == 201, response.json()
    return response.json()


# --- Anlegen ---------------------------------------------------------------

def test_create_slot(client, doctor):
    slot = make_slot(client, doctor["id"])
    assert slot["doctor_id"] == doctor["id"]
    assert slot["status"] == "available"
    assert as_time(slot["start_time"]) == TOMORROW_9
    assert as_time(slot["end_time"]) == TOMORROW_9 + timedelta(minutes=30)


def test_create_slot_converts_to_utc(client, doctor):
    # 10:00 deutscher Winterzeit (+01:00) ist 9:00 UTC
    local = TOMORROW_9.replace(hour=10, tzinfo=timezone(timedelta(hours=1)))
    response = client.post(
        "/slots",
        json={
            "doctor_id": doctor["id"],
            "start_time": local.isoformat(),
            "end_time": (local + timedelta(minutes=30)).isoformat(),
        },
    )
    assert response.status_code == 201
    start = as_time(response.json()["start_time"])
    assert start == TOMORROW_9
    assert start.utcoffset() == timedelta(0)  # Antwort ist in UTC


def test_create_slot_unknown_doctor_gives_404(client):
    response = client.post("/slots", json={"doctor_id": 999, "start_time": at(0), "end_time": at(30)})
    assert response.status_code == 404


def test_create_slot_without_timezone_gives_422(client, doctor):
    naive = TOMORROW_9.replace(tzinfo=None)
    response = client.post(
        "/slots",
        json={
            "doctor_id": doctor["id"],
            "start_time": naive.isoformat(),
            "end_time": (naive + timedelta(minutes=30)).isoformat(),
        },
    )
    assert response.status_code == 422


def test_create_slot_end_before_start_gives_422(client, doctor):
    response = client.post(
        "/slots", json={"doctor_id": doctor["id"], "start_time": at(30), "end_time": at(0)}
    )
    assert response.status_code == 422


def test_create_slot_in_past_gives_422(client, doctor):
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    response = client.post(
        "/slots",
        json={
            "doctor_id": doctor["id"],
            "start_time": yesterday.isoformat(),
            "end_time": (yesterday + timedelta(minutes=30)).isoformat(),
        },
    )
    assert response.status_code == 422


# --- Überschneidungen ------------------------------------------------------

@pytest.mark.parametrize(
    "start_min, end_min",
    [
        (0, 30),    # genau gleich
        (15, 45),   # fängt mittendrin an
        (-15, 15),  # hört mittendrin auf
        (10, 20),   # liegt komplett innerhalb
        (-30, 60),  # umschließt den bestehenden Slot
    ],
)
def test_overlapping_slot_gives_409(client, doctor, start_min, end_min):
    make_slot(client, doctor["id"], 0, 30)  # 9:00–9:30
    response = client.post(
        "/slots",
        json={"doctor_id": doctor["id"], "start_time": at(start_min), "end_time": at(end_min)},
    )
    assert response.status_code == 409


def test_slots_directly_after_each_other_are_ok(client, doctor):
    make_slot(client, doctor["id"], 0, 30)   # 9:00–9:30
    make_slot(client, doctor["id"], 30, 60)  # 9:30–10:00 -> keine Überschneidung
    make_slot(client, doctor["id"], -30, 0)  # 8:30–9:00  -> keine Überschneidung


def test_same_time_for_other_doctor_is_ok(client, doctor, cardiology):
    other = client.post(
        "/doctors", json={"first_name": "Ben", "last_name": "Puls", "specialty_id": cardiology["id"]}
    ).json()
    make_slot(client, doctor["id"], 0, 30)
    make_slot(client, other["id"], 0, 30)


def test_cancelled_slot_does_not_block(client, session, doctor):
    slot = make_slot(client, doctor["id"], 0, 30)
    # Absagen per API kommt erst in Schritt 7 -> Status direkt in der DB ändern
    db_slot = session.get(Slot, slot["id"])
    db_slot.status = SlotStatus.CANCELLED
    session.add(db_slot)
    session.commit()

    make_slot(client, doctor["id"], 0, 30)  # gleiche Zeit ist jetzt wieder frei


# --- Suchen / Lesen --------------------------------------------------------

def test_list_slots_sorted_by_time(client, doctor):
    make_slot(client, doctor["id"], 60, 90)
    make_slot(client, doctor["id"], 0, 30)
    starts = [as_time(s["start_time"]) for s in client.get("/slots").json()]
    assert starts == [TOMORROW_9, TOMORROW_9 + timedelta(minutes=60)]


def test_list_slots_filter_by_doctor(client, doctor, cardiology):
    other = client.post(
        "/doctors", json={"first_name": "Ben", "last_name": "Puls", "specialty_id": cardiology["id"]}
    ).json()
    make_slot(client, doctor["id"])
    make_slot(client, other["id"])
    result = client.get("/slots", params={"doctor_id": other["id"]}).json()
    assert [s["doctor_id"] for s in result] == [other["id"]]


def test_list_slots_filter_by_status(client, session, doctor):
    free = make_slot(client, doctor["id"], 0, 30)
    booked = make_slot(client, doctor["id"], 30, 60)
    db_slot = session.get(Slot, booked["id"])
    db_slot.status = SlotStatus.BOOKED
    session.add(db_slot)
    session.commit()

    result = client.get("/slots", params={"status": "available"}).json()
    assert [s["id"] for s in result] == [free["id"]]


def test_list_slots_filter_by_time_range(client, doctor):
    make_slot(client, doctor["id"], 0, 30)                # morgen 9:00
    later = make_slot(client, doctor["id"], 24 * 60, 24 * 60 + 30)  # übermorgen 9:00
    result = client.get(
        "/slots",
        params={"start_from": at(12 * 60), "start_until": at(48 * 60)},  # ab morgen 21:00
    ).json()
    assert [s["id"] for s in result] == [later["id"]]


def test_list_slots_time_filter_without_timezone_gives_422(client):
    naive = TOMORROW_9.replace(tzinfo=None).isoformat()
    assert client.get("/slots", params={"start_from": naive}).status_code == 422


def test_get_slot(client, doctor):
    slot = make_slot(client, doctor["id"])
    response = client.get(f"/slots/{slot['id']}")
    assert response.status_code == 200
    assert response.json() == slot


def test_get_unknown_slot_gives_404(client):
    assert client.get("/slots/999").status_code == 404


# --- Löschen ---------------------------------------------------------------

def test_delete_slot(client, doctor):
    slot = make_slot(client, doctor["id"])
    assert client.delete(f"/slots/{slot['id']}").status_code == 204
    assert client.get(f"/slots/{slot['id']}").status_code == 404


def test_delete_booked_slot_gives_409(client, session, doctor):
    slot = make_slot(client, doctor["id"])
    patient = client.post(
        "/patients",
        json={
            "first_name": "Max",
            "last_name": "Muster",
            "birth_date": "1980-05-17",
            "insurance_number": "A123456789",
            "email": "max.muster@example.com",
            "phone": "0170 1234567",
        },
    ).json()
    # Buchen per API kommt erst in Schritt 6 -> Termin direkt in die DB schreiben
    session.add(Appointment(patient_id=patient["id"], slot_id=slot["id"]))
    session.commit()

    assert client.delete(f"/slots/{slot['id']}").status_code == 409
