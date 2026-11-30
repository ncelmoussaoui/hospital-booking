# Slot-Model (SQLModel-Tabelle): ein buchbarer Zeitfenster-Eintrag eines Arztes.
# id = PK; doctor_id = FK auf doctor.id (indexed); status default "available" (Enum).
# start_time/end_time Pflichtfelder; status steuert Buchbarkeit (available/booked/cancelled).
from datetime import datetime
from enum import Enum
from typing import Optional
from sqlmodel import SQLModel, Field

class SlotStatus(str, Enum):
    AVAILABLE = "available"
    BOOKED = "booked"
    CANCELLED = "cancelled"

class Slot(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    doctor_id: int = Field(foreign_key="doctor.id", index=True)
    start_time: datetime
    end_time: datetime
    status: SlotStatus = Field(default=SlotStatus.AVAILABLE)