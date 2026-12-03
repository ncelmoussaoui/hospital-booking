# Appointment-Model (SQLModel-Tabelle): verknüpft Patient + Slot zu einem Termin.
# id = PK; patient_id/slot_id = FKs (slot_id unique → 1 Slot = max. 1 Termin).
# status default "scheduled"; created_at wird automatisch beim Anlegen gesetzt.
#
# Das "unique" auf slot_id ist die letzte Sicherung gegen Doppelbuchungen:
# Selbst wenn im Code etwas schiefgeht, lehnt die Datenbank einen zweiten
# Termin für denselben Slot ab.
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlmodel import Field, SQLModel


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Appointment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id", index=True)
    slot_id: int = Field(foreign_key="slot.id", unique=True, index=True)  # Ein Slot = max. ein Termin
    status: AppointmentStatus = Field(default=AppointmentStatus.SCHEDULED)
    # Mit Zeitzone (UTC) – SQLModel lehnt Zeitangaben ohne Zeitzone ab
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AppointmentCreate(SQLModel):
    """Was der Client zum Buchen schickt: wer bucht welchen Slot."""
    patient_id: int
    slot_id: int


class AppointmentRead(SQLModel):
    """Was die API zurückgibt."""
    id: int
    patient_id: int
    slot_id: int
    status: AppointmentStatus
    created_at: datetime
