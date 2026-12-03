# Patient-Model (SQLModel-Tabelle): speichert Stammdaten eines Patienten.
# id = Auto-Increment PK; insurance_number ist unique + indexed (schnelle Suche, keine Duplikate).
# Pflichtfelder: first_name, last_name, birth_date, insurance_number, email, phone.
#
# Gleiches Muster wie bei Specialty/Doctor: Base / Tabelle / Create / Read / Update.
# Datenschutz: nur Testdaten verwenden, nie echte Patientendaten!
#
# Prüfungen (Schritt 9 erweitert):
#   - Leerzeichen am Rand werden entfernt, nur Leerzeichen -> 422
#   - Geburtsdatum: nicht in der Zukunft, nicht vor 1900
#   - Telefon: nur Ziffern, Leerzeichen, + ( ) / - und mindestens 5 Ziffern
#   - Versichertennummer: wird vereinheitlicht ("a 123" -> "A123"), nur Buchstaben/Ziffern
import re
from datetime import date
from typing import Optional

from pydantic import ConfigDict, EmailStr, field_validator
from sqlmodel import Field, SQLModel

OLDEST_BIRTH_DATE = date(1900, 1, 1)
PHONE_ALLOWED = re.compile(r"^\+?[0-9 ()/-]+$")


def check_birth_date(value: Optional[date]) -> Optional[date]:
    """Ein Geburtsdatum in der Zukunft oder vor 1900 ist ein Tippfehler -> 422."""
    if value is None:
        return value
    if value > date.today():
        raise ValueError("Geburtsdatum darf nicht in der Zukunft liegen")
    if value < OLDEST_BIRTH_DATE:
        raise ValueError("Geburtsdatum darf nicht vor 1900 liegen")
    return value


def check_phone(value: Optional[str]) -> Optional[str]:
    """Erlaubt z. B. "0170 1234567", "+49 (30) 123-456", "030/123456"."""
    if value is None:
        return value
    if not PHONE_ALLOWED.match(value) or sum(c.isdigit() for c in value) < 5:
        raise ValueError("Telefonnummer: nur Ziffern, Leerzeichen, + ( ) / - und mindestens 5 Ziffern")
    return value


def normalize_insurance_number(value: Optional[str]) -> Optional[str]:
    """Gleiche Nummer = gleiche Schreibweise: Leerzeichen raus, Großbuchstaben.
    Sonst gäbe es "A123" und "a 123" als zwei verschiedene Patienten."""
    if value is None:
        return value
    value = value.replace(" ", "").upper()
    if not value.isalnum():
        raise ValueError("Versichertennummer: nur Buchstaben und Ziffern")
    return value


class PatientBase(SQLModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    birth_date: date
    insurance_number: str = Field(min_length=1, max_length=20)
    # EmailStr prüft das Format (braucht das Paket email-validator)
    email: EmailStr = Field(max_length=255)
    phone: str = Field(min_length=1, max_length=30)


class Patient(PatientBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    insurance_number: str = Field(min_length=1, max_length=20, unique=True, index=True)


class PatientCreate(PatientBase):
    # Die Validatoren stehen hier und in PatientUpdate (nicht in PatientBase),
    # weil SQLModel-Tabellen (table=True) Eingaben nicht automatisch prüfen.
    _check_birth_date = field_validator("birth_date")(check_birth_date)
    _check_phone = field_validator("phone")(check_phone)
    _normalize_insurance_number = field_validator("insurance_number")(normalize_insurance_number)


class PatientRead(PatientBase):
    id: int


class PatientUpdate(SQLModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    birth_date: Optional[date] = None
    insurance_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, min_length=1, max_length=30)

    _check_birth_date = field_validator("birth_date")(check_birth_date)
    _check_phone = field_validator("phone")(check_phone)
    _normalize_insurance_number = field_validator("insurance_number")(normalize_insurance_number)
