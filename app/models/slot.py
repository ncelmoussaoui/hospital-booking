# Slot-Model (SQLModel-Tabelle): ein buchbares Zeitfenster eines Arztes,
# z. B. "Dr. Herz, 04.01., 9:00–9:30 Uhr".
# id = PK; doctor_id = FK auf doctor.id (indexed); status default "available" (Enum).
# status steuert die Buchbarkeit (available/booked/cancelled).
#
# Zeiten: immer MIT Zeitzone. Die Datenbank speichert sie in UTC
# (Spaltentyp "timestamp with time zone"), die API gibt sie in UTC zurück ("...Z").
#
# Gleiches Muster wie bei Doctor/Patient: Base / Tabelle / Create / Read.
# (Ein Update gibt es nicht: Umbuchen kommt in Schritt 7.)
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Optional

from pydantic import AwareDatetime, model_validator
from sqlmodel import Field, SQLModel


class SlotStatus(str, Enum):
    AVAILABLE = "available"
    BOOKED = "booked"
    CANCELLED = "cancelled"


# Schritt 9: sinnvolle Länge eines Termins
MIN_DURATION = timedelta(minutes=5)
MAX_DURATION = timedelta(hours=8)


class SlotBase(SQLModel):
    doctor_id: int = Field(foreign_key="doctor.id", index=True)
    start_time: datetime
    end_time: datetime


class Slot(SlotBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    status: SlotStatus = Field(default=SlotStatus.AVAILABLE)


class SlotCreate(SlotBase):
    # AwareDatetime: Zeit OHNE Zeitzone (z. B. "2027-01-04T09:00") -> 422.
    # Sonst wüsste niemand, ob 9 Uhr deutscher Zeit oder UTC gemeint ist.
    start_time: AwareDatetime
    end_time: AwareDatetime

    @model_validator(mode="after")
    def check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("end_time muss nach start_time liegen")
        if not MIN_DURATION <= self.end_time - self.start_time <= MAX_DURATION:
            raise ValueError("Ein Slot muss zwischen 5 Minuten und 8 Stunden lang sein")
        if self.start_time <= datetime.now(timezone.utc):
            raise ValueError("Slots können nur für die Zukunft angelegt werden")
        return self


class SlotRead(SlotBase):
    id: int
    status: SlotStatus
