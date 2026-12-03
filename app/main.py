from fastapi import FastAPI

from app.routers import appointments, auth, doctors, patients, slots, specialties

# Die Tabellen legt NICHT mehr die App an, sondern Alembic:
#   alembic upgrade head
# (siehe Ordner migrations/ und ROADMAP.md, Schritt 2)

app = FastAPI(
    title="Hospital Booking API",
    description="Terminbuchung für Krankenhäuser – Basis für AI Agent",
    version="0.1.0",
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