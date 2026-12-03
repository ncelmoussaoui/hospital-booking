from sqlmodel import create_engine, Session
from app.config import settings

# Die Engine ist der Motor, der die Verbindung zur DB hält.
# echo: Jede SQL-Abfrage im Terminal anzeigen (gut zum Lernen und Fehlersuchen).
# Seit Schritt 9 standardmäßig AUS – sonst stehen alle Patientendaten im Log
# (Datenschutz!). Einschalten in .env mit: SQL_ECHO=true
engine = create_engine(settings.DATABASE_URL, echo=settings.SQL_ECHO)

def get_session():
    """Gibt eine neue Datenbank-Session zurück (wird von FastAPI genutzt)."""
    with Session(engine) as session:
        yield session
