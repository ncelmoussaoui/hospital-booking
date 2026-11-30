# Doctor-Model (SQLModel-Tabelle): speichert Ärzte der Klinik.
# id = Auto-Increment PK; specialty ist indexed (schnelle Suche/Filter nach Fachrichtung).
# Pflichtfelder: first_name, last_name, specialty.
from typing import Optional
from sqlmodel import SQLModel, Field

class Doctor(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    first_name: str
    last_name: str
    specialty: str = Field(index=True)  # z.B. Kardiologie, Dermatologie