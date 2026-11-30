from fastapi import FastAPI

# Die Tabellen legt NICHT mehr die App an, sondern Alembic:
#   alembic upgrade head
# (siehe Ordner migrations/ und ROADMAP.md, Schritt 2)

app = FastAPI(
    title="Hospital Booking API",
    description="Terminbuchung für Krankenhäuser – Basis für AI Agent",
    version="0.1.0",
)

@app.get("/health")
def health_check():
    return {"status": "ok"}