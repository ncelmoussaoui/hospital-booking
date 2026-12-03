# conftest.py: gemeinsame Test-Bausteine ("Fixtures") für alle Testdateien.
# pytest findet diese Datei automatisch.
#
# Seit Schritt 6 laufen die Tests gegen eine ECHTE PostgreSQL-Datenbank
# (statt SQLite im Arbeitsspeicher). Grund: Nur Postgres kann zeigen, ob der
# Schutz vor gleichzeitigen Buchungen (SELECT ... FOR UPDATE) wirklich funktioniert.
#
# Die Test-Datenbank heißt "hospital_test" und liegt im selben Docker-Container
# wie die richtige Datenbank "hospital". Sie wird automatisch angelegt und vor
# JEDEM Test geleert -> jeder Test startet mit leeren Tabellen.
#
# Voraussetzung: Docker läuft (docker compose up -d).
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import make_url, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError
from sqlmodel import Session, SQLModel, create_engine

import app.models  # noqa: F401  (damit SQLModel alle Tabellen kennt)
from app.config import settings
from app.database import get_session
from app.main import app

TEST_DB_NAME = "hospital_test"


def test_database_url() -> URL:
    """Adresse der Test-Datenbank – mit Sicherheitsprüfung."""
    if settings.TEST_DATABASE_URL:
        url = make_url(settings.TEST_DATABASE_URL)
    else:
        url = make_url(settings.DATABASE_URL).set(database=TEST_DB_NAME)
    # SICHERUNG: Die Tests leeren alle Tabellen. Das darf NIE die echte DB treffen.
    if url.database == make_url(settings.DATABASE_URL).database or not url.database.endswith("_test"):
        raise RuntimeError(f"Test-Datenbank '{url.database}' muss anders heißen und auf _test enden!")
    return url


test_database_url.__test__ = False  # sagt pytest: das ist keine Testfunktion


def create_database_if_missing(url: URL) -> None:
    """Legt die Test-Datenbank an, falls es sie noch nicht gibt."""
    # Verbinden mit der Standard-Datenbank "postgres" – die gibt es immer.
    # AUTOCOMMIT, weil CREATE DATABASE nicht in einer Transaktion laufen darf.
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        ).first()
        if exists is None:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine():
    """Einmal pro Testlauf: Test-DB anlegen und Tabellen frisch erzeugen."""
    url = test_database_url()
    try:
        create_database_if_missing(url)
    except OperationalError:
        pytest.exit("Postgres nicht erreichbar – läuft Docker? -> docker compose up -d", returncode=1)

    engine = create_engine(url)
    # Tabellen löschen und neu anlegen, damit sie immer zu den Models passen.
    # (In der echten DB macht das Alembic – hier in der Test-DB ist es ok.)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """Vor jedem Test: alle Tabellen leeren. Danach eine Session für direkte DB-Zugriffe."""
    tables = ", ".join(f'"{t.name}"' for t in SQLModel.metadata.sorted_tables)
    with engine.begin() as conn:
        # RESTART IDENTITY: ids fangen wieder bei 1 an · CASCADE: auch abhängige Zeilen
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(engine, session):
    # dependency_overrides: Statt der echten get_session bekommt jeder Endpunkt
    # eine Session auf die Test-DB. Wichtig: JEDE Anfrage bekommt ihre EIGENE
    # Session (wie im echten Betrieb) – sonst könnten wir keine gleichzeitigen
    # Buchungen testen.
    def get_test_session():
        with Session(engine) as test_session:
            yield test_session

    app.dependency_overrides[get_session] = get_test_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def cardiology(client):
    """Ein fertig angelegtes Fachgebiet für Tests, die eins brauchen."""
    response = client.post("/specialties", json={"name": "Kardiologie"})
    return response.json()
