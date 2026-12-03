# Testdaten-Skript ("Seed", Schritt 9): füllt die Datenbank mit Beispieldaten,
# damit man die App sofort ausprobieren und vorführen kann.
#
# Aufruf (im Projektordner, venv aktiv, Docker läuft):
#     python -m app.seed            # nur wenn noch keine Ärzte/Patienten da sind
#     python -m app.seed --reset    # vorher alles löschen (AUSSER Admin-Konten)
#     python -m app.seed --days 20  # Slots für 20 statt 5 Werktage (z. B. Live-Demo)
#
# Alle Namen sind AUSGEDACHT, alle E-Mails enden auf "example.com"
# (eine Domain, die es für Beispiele gibt – dort kommt nie eine Mail an).
# Datenschutz: nie echte Patientendaten verwenden!
import argparse
import sys
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlmodel import Session, delete, select

from app.config import settings
from app.models import (
    Appointment,
    Doctor,
    DoctorCreate,
    Patient,
    PatientCreate,
    Slot,
    SlotStatus,
    Specialty,
    SpecialtyCreate,
    User,
    UserRole,
)
from app.security import hash_password

# Ein Passwort für ALLE Demo-Konten – nur für Demo-Zwecke!
DEMO_PASSWORD = "demo1234"

# Sprechstunden in deutscher Zeit; gespeichert wird in UTC.
# ZoneInfo kennt Sommer- und Winterzeit automatisch.
BERLIN = ZoneInfo("Europe/Berlin")
OFFICE_HOURS = (time(9, 0), time(12, 0))
SLOT_LENGTH = timedelta(minutes=30)
WORKDAYS_AHEAD = 5

SPECIALTIES = [
    ("Allgemeinmedizin", "Hausärztliche Versorgung, erste Anlaufstelle"),
    ("Kardiologie", "Herz und Kreislauf"),
    ("Dermatologie", "Haut, Haare und Nägel"),
    ("Neurologie", "Gehirn, Rückenmark und Nerven"),
    ("Orthopädie", "Knochen, Gelenke und Muskeln"),
    ("Hals-Nasen-Ohren-Heilkunde", "Ohren, Nase, Hals und Stimme"),
]

# (Vorname, Nachname, Fachgebiet)
DOCTORS = [
    ("Anna", "Becker", "Allgemeinmedizin"),
    ("Jonas", "Wolf", "Kardiologie"),
    ("Lea", "Schäfer", "Kardiologie"),
    ("Paul", "Krüger", "Dermatologie"),
    ("Sofia", "Neumann", "Neurologie"),
    ("David", "Hoffmann", "Orthopädie"),
    ("Mia", "Schulz", "Orthopädie"),
    ("Elias", "Braun", "Hals-Nasen-Ohren-Heilkunde"),
]

# (Vorname, Nachname, Geburtsdatum)
PATIENTS = [
    ("Max", "Mustermann", date(1985, 3, 14)),
    ("Erika", "Musterfrau", date(1972, 11, 2)),
    ("Lukas", "Beispiel", date(1999, 7, 21)),
    ("Emma", "Probe", date(2004, 1, 9)),
    ("Noah", "Testmann", date(1958, 5, 30)),
]


class SeedError(Exception):
    """Seed abgebrochen (z. B. Datenbank nicht leer)."""


def email_for(first: str, last: str) -> str:
    """"Lea", "Schäfer" -> "lea.schaefer@example.com" (ohne Umlaute)."""
    name = f"{first}.{last}".lower()
    for umlaut, plain in {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}.items():
        name = name.replace(umlaut, plain)
    return f"{name}@example.com"


def next_workdays(today: date, count: int) -> list[date]:
    """Die nächsten `count` Werktage (Mo–Fr) ab MORGEN."""
    days, day = [], today
    while len(days) < count:
        day += timedelta(days=1)
        if day.weekday() < 5:  # 0 = Montag … 4 = Freitag
            days.append(day)
    return days


def slot_times(day: date):
    """Alle 30-Minuten-Slots eines Tages in der Sprechstunde, als UTC-Zeiten."""
    start = datetime.combine(day, OFFICE_HOURS[0], tzinfo=BERLIN)
    end_of_day = datetime.combine(day, OFFICE_HOURS[1], tzinfo=BERLIN)
    while start + SLOT_LENGTH <= end_of_day:
        yield start.astimezone(timezone.utc), (start + SLOT_LENGTH).astimezone(timezone.utc)
        start += SLOT_LENGTH


def reset(session: Session) -> None:
    """Löscht alle Daten AUSSER Admin-Konten (Reihenfolge wegen Fremdschlüsseln:
    erst das, was auf andere verweist)."""
    session.exec(delete(Appointment))
    session.exec(delete(Slot))
    session.exec(delete(User).where(User.role != UserRole.ADMIN))
    session.exec(delete(Patient))
    session.exec(delete(Doctor))
    session.exec(delete(Specialty))
    session.commit()


def seed(session: Session, today: date | None = None, workdays: int = WORKDAYS_AHEAD) -> dict[str, int]:
    """Legt alle Beispieldaten an und gibt zurück, wie viele es von jedem sind."""
    if session.exec(select(Doctor)).first() or session.exec(select(Patient)).first():
        raise SeedError("Datenbank ist nicht leer – zum Neu-Anlegen: python -m app.seed --reset")
    if today is None:
        today = datetime.now(BERLIN).date()
    password_hash = hash_password(DEMO_PASSWORD)  # einmal hashen, für alle Konten

    # 1. Fachgebiete (über die Create-Schemas -> dieselben Prüfungen wie in der API)
    specialties = {}
    for name, description in SPECIALTIES:
        specialty = Specialty.model_validate(SpecialtyCreate(name=name, description=description))
        session.add(specialty)
        specialties[name] = specialty
    session.flush()  # ids vergeben lassen

    # 2. Ärzte + Login-Konten
    doctors = []
    for first, last, specialty_name in DOCTORS:
        doctor = Doctor.model_validate(
            DoctorCreate(first_name=first, last_name=last, specialty_id=specialties[specialty_name].id)
        )
        session.add(doctor)
        session.flush()
        session.add(User(email=email_for(first, last), hashed_password=password_hash,
                         role=UserRole.DOCTOR, doctor_id=doctor.id))
        doctors.append(doctor)

    # 3. Patienten + Login-Konten
    patients = []
    for number, (first, last, birth_date) in enumerate(PATIENTS, start=1):
        patient = Patient.model_validate(PatientCreate(
            first_name=first, last_name=last, birth_date=birth_date,
            insurance_number=f"X{number:09d}",  # ausgedacht: X000000001 …
            email=email_for(first, last), phone=f"0170 000000{number}",
        ))
        session.add(patient)
        session.flush()
        session.add(User(email=email_for(first, last), hashed_password=password_hash,
                         role=UserRole.PATIENT, patient_id=patient.id))
        patients.append(patient)

    # 4. Slots: jeder Arzt, die nächsten Werktage (Standard 5), 9–12 Uhr im 30-Minuten-Takt
    slots_by_doctor = {doctor.id: [] for doctor in doctors}
    for doctor in doctors:
        for day in next_workdays(today, workdays):
            for start, end in slot_times(day):
                slot = Slot(doctor_id=doctor.id, start_time=start, end_time=end)
                session.add(slot)
                slots_by_doctor[doctor.id].append(slot)
    session.flush()

    # 5. Ein paar Termine, damit "Meine Termine" nicht leer ist:
    #    Patient 1 bei Arzt 1, Patient 2 bei Arzt 2, … (jeweils ein anderer Slot)
    appointments = 0
    for i, patient in enumerate(patients):
        doctor = doctors[i % len(doctors)]
        slot = slots_by_doctor[doctor.id][i * 2]  # verschiedene Uhrzeiten
        slot.status = SlotStatus.BOOKED
        session.add(Appointment(patient_id=patient.id, slot_id=slot.id))
        appointments += 1

    session.commit()
    return {
        "Fachgebiete": len(specialties),
        "Ärzte": len(doctors),
        "Patienten": len(patients),
        "Slots": sum(len(s) for s in slots_by_doctor.values()),
        "Termine": appointments,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Beispieldaten anlegen")
    parser.add_argument("--reset", action="store_true", help="vorher alles außer Admins löschen")
    parser.add_argument("--days", type=int, default=WORKDAYS_AHEAD, choices=range(1, 61),
                        metavar="1-60", help=f"Werktage mit Slots (Standard {WORKDAYS_AHEAD})")
    args = parser.parse_args()

    # Sicherung: Auf dem echten Server (Schritt 12) darf das NIE laufen
    if settings.APP_ENV == "production":
        sys.exit("Abbruch: APP_ENV=production – Testdaten gehören nicht auf den echten Server.")

    # Erst hier importieren: Die Tests sollen die echte DB-Verbindung nicht anfassen
    from app.database import engine

    with Session(engine) as session:
        if args.reset:
            answer = input("Wirklich ALLE Daten außer Admin-Konten löschen? (ja/nein): ")
            if answer.strip().lower() != "ja":
                sys.exit("Abgebrochen – nichts gelöscht.")
            reset(session)
        try:
            counts = seed(session, workdays=args.days)
        except SeedError as error:
            sys.exit(str(error))

    print("Beispieldaten angelegt:")
    for name, count in counts.items():
        print(f"  {name}: {count}")
    print(f"\nDemo-Logins (Passwort für alle: {DEMO_PASSWORD}):")
    print(f"  Arzt:    {email_for(*DOCTORS[0][:2])}")
    print(f"  Patient: {email_for(*PATIENTS[0][:2])}")
    print("  Admin:   dein eigenes Admin-Konto")


if __name__ == "__main__":
    main()
