# Specialty-Model: ein Fachgebiet der Klinik (z. B. Kardiologie, Dermatologie).
# Eigene Tabelle statt freiem Text beim Arzt: keine Tippfehler-Varianten,
# saubere Filterliste fürs Frontend und später (Schritt 20) KI-Embeddings pro Fachgebiet.
#
# Muster aus der SQLModel-Doku:
#   SpecialtyBase   = gemeinsame Felder
#   Specialty       = die Tabelle (table=True)
#   SpecialtyCreate = was der Client beim Anlegen schickt
#   SpecialtyRead   = was die API zurückgibt (mit id)
#   SpecialtyUpdate = für PATCH: alle Felder optional
from typing import Optional

from pydantic import ConfigDict
from sqlmodel import SQLModel, Field


class SpecialtyBase(SQLModel):
    # Schritt 9: Leerzeichen am Anfang/Ende entfernen ("  Anna " -> "Anna").
    # Eine Eingabe nur aus Leerzeichen wird dadurch leer -> 422.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None


class Specialty(SpecialtyBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(min_length=1, max_length=100, unique=True, index=True)


class SpecialtyCreate(SpecialtyBase):
    pass


class SpecialtyRead(SpecialtyBase):
    id: int


class SpecialtyUpdate(SQLModel):
    # Schritt 9: Leerzeichen am Anfang/Ende entfernen ("  Anna " -> "Anna").
    # Eine Eingabe nur aus Leerzeichen wird dadurch leer -> 422.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    description: Optional[str] = None
