from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.errors import register_error_handlers
from app.routers import appointments, auth, doctors, patients, slots, specialties

# Die Tabellen legt NICHT mehr die App an, sondern Alembic:
#   alembic upgrade head
# (siehe Ordner migrations/ und ROADMAP.md, Schritt 2)

app = FastAPI(
    title="Hospital Booking API",
    description=(
        "Terminbuchung für Krankenhäuser – Basis für AI Agent.\n\n"
        "**Demo-Projekt: Bitte keine echten Daten eingeben.** "
        "Alle Patienten, Ärzte und Termine sind ausgedacht."
    ),
    version="0.1.0",
)

# Zentrale Fehler-Handler (Schritt 9, siehe app/errors.py)
register_error_handlers(app)

# CORS (Schritt 14): Der Browser darf die API nur von diesen Frontend-Adressen aus
# aufrufen. Login läuft über den Header "Authorization: Bearer …", nicht über
# Cookies -> allow_credentials bleibt aus (sicherer).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Endpunkte aus app/routers/ einbinden
app.include_router(auth.router)
app.include_router(specialties.router)
app.include_router(doctors.router)
app.include_router(patients.router)
app.include_router(slots.router)
app.include_router(appointments.router)

@app.get("/health")
def health_check():
    return {"status": "ok"}