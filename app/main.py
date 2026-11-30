from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlmodel import SQLModel
from app.database import engine

# WICHTIG: Die Models müssen importiert werden, damit SQLModel sie kennt!
from app.models import Patient, Doctor, Slot, Appointment

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Dieser Code läuft beim Start der App
    print("Erstelle Tabellen in der Datenbank (falls nicht vorhanden)...")
    SQLModel.metadata.create_all(engine)
    yield
    # Dieser Code läuft beim Herunterfahren der App (brauchen wir gerade nicht)

app = FastAPI(
    title="Hospital Booking API",
    description="Terminbuchung für Krankenhäuser – Basis für AI Agent",
    version="0.1.0",
    lifespan=lifespan, # Hier übergeben wir die Start-Logik
)

@app.get("/health")
def health_check():
    return {"status": "ok"}