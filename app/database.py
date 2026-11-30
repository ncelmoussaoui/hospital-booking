from sqlmodel import create_engine, Session
from app.config import settings

# Die Engine ist der Motor, der die Verbindung zur DB hält.
# echo=True bedeutet: Wir sehen im Terminal jede SQL-Abfrage (gut zum Lernen!).
engine = create_engine(settings.DATABASE_URL, echo=True)

def get_session():
    """Gibt eine neue Datenbank-Session zurück (wird später von FastAPI genutzt)."""
    with Session(engine) as session:
        yield session