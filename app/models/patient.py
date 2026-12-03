# Patient-Model (SQLModel-Tabelle): speichert Stammdaten eines Patienten.
# id = Auto-Increment PK; insurance_number ist unique + indexed (schnelle Suche, keine Duplikate).
# Pflichtfelder: first_name, last_name, birth_date, insurance_number, email, phone.
#
# Gleiches Muster wie bei Specialty/Doctor: Base / Tabelle / Create / Read / Update.
# Datenschutz: nur Testdaten verwenden, nie echte Patientendaten!
from datetime import date
from typing import Optional

from pydantic import EmailStr, field_validator
from sqlmodel import Field, SQLModel


def birth_date_not_in_future(value: Optional[date]) -> Optional[date]:
    """Ein Geburtsdatum in der Zukunft ist ein Tippfehler -> 422."""
    if value is not None and value > date.today():
        raise ValueError("Geburtsdatum darf nicht in der Zukunft liegen")
    return value


class PatientBase(SQLModel):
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
    # Der Validator steht hier und in PatientUpdate (nicht in PatientBase),
    # weil SQLModel-Tabellen (table=True) Eingaben nicht automatisch prüfen.
    _check_birth_date = field_validator("birth_date")(birth_date_not_in_future)


class PatientRead(PatientBase):
    id: int


class PatientUpdate(SQLModel):
    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    birth_date: Optional[date] = None
    insurance_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    email: Optional[EmailStr] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, min_length=1, max_length=30)

    _check_birth_date = field_validator("birth_date")(birth_date_not_in_future)
