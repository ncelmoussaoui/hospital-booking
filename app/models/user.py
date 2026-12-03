# User-Model: ein Benutzerkonto zum Einloggen (Schritt 8).
#
# Getrennt von Patient/Doctor: Das Konto enthält nur Login-Daten + Rolle und
# VERWEIST auf den Patienten bzw. Arzt, für den es steht.
#   Rolle "patient" -> patient_id ist gesetzt
#   Rolle "doctor"  -> doctor_id ist gesetzt
#   Rolle "admin"   -> keins von beiden
#
# Passwörter werden NIE im Klartext gespeichert, nur als Hash (Argon2).
# Tabellenname "user_account", weil "user" in PostgreSQL ein reserviertes Wort ist.
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import EmailStr, model_validator
from sqlmodel import Field, SQLModel

from .patient import PatientCreate


class UserRole(str, Enum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"


class User(SQLModel, table=True):
    __tablename__ = "user_account"

    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(max_length=255, unique=True, index=True)
    hashed_password: str
    role: UserRole
    # unique: Ein Patient/Arzt hat höchstens EIN Konto
    patient_id: Optional[int] = Field(default=None, foreign_key="patient.id", unique=True)
    doctor_id: Optional[int] = Field(default=None, foreign_key="doctor.id", unique=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# Passwort-Regel: mindestens 8 Zeichen (max. 128, damit niemand riesige Texte schickt)
PASSWORD_FIELD = Field(min_length=8, max_length=128)


class UserRead(SQLModel):
    """Was die API über ein Konto verrät – OHNE Passwort-Hash!"""
    id: int
    email: str
    role: UserRole
    patient_id: Optional[int]
    doctor_id: Optional[int]


class PatientRegister(PatientCreate):
    """Selbst-Registrierung: alle Patientendaten + ein Passwort.
    Die E-Mail ist gleichzeitig der Login-Name."""
    password: str = PASSWORD_FIELD


class UserCreate(SQLModel):
    """Nur für Admins: Konto für einen Arzt (oder weiteren Admin/Patienten) anlegen."""
    email: EmailStr = Field(max_length=255)
    password: str = PASSWORD_FIELD
    role: UserRole
    patient_id: Optional[int] = None
    doctor_id: Optional[int] = None

    @model_validator(mode="after")
    def check_links(self):
        # Die Verknüpfung muss zur Rolle passen
        expected = {
            UserRole.PATIENT: (True, False),
            UserRole.DOCTOR: (False, True),
            UserRole.ADMIN: (False, False),
        }[self.role]
        if (self.patient_id is not None, self.doctor_id is not None) != expected:
            raise ValueError(
                "Rolle 'patient' braucht patient_id, Rolle 'doctor' braucht doctor_id, "
                "Rolle 'admin' braucht keins von beiden"
            )
        return self


class Token(SQLModel):
    """Antwort beim Login (Format ist von OAuth2 vorgegeben)."""
    access_token: str
    token_type: str = "bearer"
