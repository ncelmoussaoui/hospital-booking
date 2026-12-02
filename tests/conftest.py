# conftest.py: gemeinsame Test-Bausteine ("Fixtures") für alle Testdateien.
# pytest findet diese Datei automatisch.
#
# Idee: Die Tests sollen NICHT die echte Postgres-DB benutzen, sondern eine
# leere SQLite-Datenbank im Arbeitsspeicher. Die ist schnell, braucht kein Docker
# und ist nach jedem Test wieder weg.
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

import app.models  # noqa: F401  (damit SQLModel alle Tabellen kennt)
from app.database import get_session
from app.main import app


@pytest.fixture
def session():
    # "sqlite://" = Datenbank nur im Arbeitsspeicher.
    # StaticPool: alle Zugriffe nutzen dieselbe Verbindung, sonst wäre jede
    # Verbindung eine neue, leere Datenbank.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # SQLite prüft Fremdschlüssel nur, wenn man es einschaltet (Postgres immer).
    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)  # in Tests ok – echte DB macht Alembic
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def client(session):
    # dependency_overrides: Statt der echten get_session bekommt jeder
    # Endpunkt unsere Test-Session untergeschoben.
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def cardiology(client):
    """Ein fertig angelegtes Fachgebiet für Tests, die eins brauchen."""
    response = client.post("/specialties", json={"name": "Kardiologie"})
    return response.json()
