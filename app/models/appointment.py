# Appointment-Model (SQLModel-Tabelle): verknüpft Patient + Slot zu einem Termin.
# id = PK; patient_id/slot_id = FKs.
# status default "scheduled"; created_at wird automatisch beim Anlegen gesetzt.
#
# Letzte Sicherung gegen Doppelbuchungen: ein "partieller" Unique-Index.
#   Regel: Pro Slot darf es höchstens EINEN Termin geben, der NICHT storniert ist.
#   Stornierte Termine bleiben als Verlauf in der Tabelle, blockieren den Slot aber nicht.
#   (Bis Schritt 6 galt "unique" für ALLE Termine – dann hätte man einen
#   stornierten Slot nie wieder buchen können.)
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import Index, text
from sqlmodel import Field, SQLModel


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Appointment(SQLModel, table=True):
    __table_args__ = (
        Index(
            "uq_appointment_active_slot",
            "slot_id",
            unique=True,
            # 'CANCELLED' in Großbuchstaben: So speichert die DB die Enum-Werte
            postgresql_where=text("status <> 'CANCELLED'"),
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id", index=True)
    slot_id: int = Field(foreign_key="slot.id", index=True)  # unique: siehe Index oben
    status: AppointmentStatus = Field(default=AppointmentStatus.SCHEDULED)
    # Mit Zeitzone (UTC) – SQLModel lehnt Zeitangaben ohne Zeitzone ab
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AppointmentCreate(SQLModel):
    """Was der Client zum Buchen schickt: wer bucht welchen Slot."""
    patient_id: int
    slot_id: int


class AppointmentReschedule(SQLModel):
    """Was der Client zum Umbuchen schickt: der neue Slot."""
    slot_id: int


class AppointmentRead(SQLModel):
    """Was die API zurückgibt."""
    id: int
    patient_id: int
    slot_id: int
    status: AppointmentStatus
    created_at: datetime
