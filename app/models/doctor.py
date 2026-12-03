# Doctor-Model (SQLModel-Tabelle): speichert Ärzte der Klinik.
# id = Auto-Increment PK; specialty_id = Fremdschlüssel auf specialty.id
# (indexed, damit die Suche/Filter nach Fachgebiet schnell ist).
# Pflichtfelder: first_name, last_name, specialty_id.
#
# Gleiches Muster wie bei Specialty: Base / Tabelle / Create / Read / Update.
from typing import Optional

from pydantic import ConfigDict
from sqlmodel import SQLModel, Field


class DoctorBase(SQLModel):
    # Schritt 9: Leerzeichen am Anfang/Ende entfernen ("  Anna " -> "Anna").
    # Eine Eingabe nur aus Leerzeichen wird dadurch leer -> 422.
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    specialty_id: int = Field(foreign_key="specialty.id", index=True)


class Doctor(DoctorBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)


class DoctorCreate(DoctorBase):
    pass


class DoctorRead(DoctorBase):
    id: int


class DoctorUpdate(SQLModel):
    # Schritt 9: Leerzeichen am Anfang/Ende entfernen ("  Anna " -> "Anna").
    # Eine Eingabe nur aus Leerzeichen wird dadurch leer -> 422.
    model_config = ConfigDict(str_strip_whitespace=True)

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    specialty_id: Optional[int] = None
