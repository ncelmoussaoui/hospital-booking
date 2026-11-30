# Patient-Model (SQLModel-Tabelle): speichert Stammdaten eines Patienten.
# id = Auto-Increment PK; insurance_number ist unique + indexed (schnelle Suche, keine Duplikate).
# Pflichtfelder: first_name, last_name, birth_date, insurance_number, email, phone.
from datetime import date
from typing import Optional
from sqlmodel import SQLModel, Field

class Patient(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    first_name: str
    last_name: str
    birth_date: date
    insurance_number: str = Field(unique=True, index=True)
    email: str
    phone: str