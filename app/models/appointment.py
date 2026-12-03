# Appointment-Model (SQLModel-Tabelle): verknüpft Patient + Slot zu einem Termin.
# id = PK; patient_id/slot_id = FKs (slot_id unique → 1 Slot = max. 1 Termin).
# status default "scheduled"; created_at wird automatisch beim Anlegen gesetzt.
from datetime import datetime, timezone
from enum import Enum
from typing import Optional
from sqlmodel import SQLModel, Field

class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class Appointment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: int = Field(foreign_key="patient.id", index=True)
    slot_id: int = Field(foreign_key="slot.id", unique=True, index=True) # Ein Slot = max. ein Termin
    status: AppointmentStatus = Field(default=AppointmentStatus.SCHEDULED)
    # Mit Zeitzone (UTC) – SQLModel lehnt Zeitangaben ohne Zeitzone ab
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))