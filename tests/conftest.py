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
#
# Login (seit Schritt 8): Der normale `client` ist als ADMIN eingeloggt (darf alles).
# Für andere Rollen: `login_as(...)` liefert passende Header, `anon_client` ist
# gar nicht eingeloggt.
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
from app.models import User, UserRole
from app.security import create_access_token, hash_password

TEST_DB_NAME = "hospital_test"

# Ein Passwort für alle Test-Konten. Der Hash wird nur EINMAL berechnet,
# weil Argon2 absichtlich langsam ist (das bremst Angreifer – und Tests).
TEST_PASSWORD = "geheim123"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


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
    admin = add_user(session, UserRole.ADMIN, "admin@example.com")
    with TestClient(app, headers=auth_header(admin)) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def anon_client(client):
    """Ein Client OHNE Login (für 401-Tests und öffentliche Endpunkte)."""
    with TestClient(app) as anon:
        yield anon


def add_user(session, role, email, patient_id=None, doctor_id=None) -> User:
    """Legt ein Konto direkt in der DB an (Passwort: TEST_PASSWORD)."""
    user = User(
        email=email, hashed_password=TEST_PASSWORD_HASH, role=role,
        patient_id=patient_id, doctor_id=doctor_id,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def auth_header(user: User) -> dict:
    """Header, mit dem eine Anfrage als dieser Benutzer läuft."""
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def login_as(session):
    """Konto anlegen und Login-Header zurückgeben, z. B.:
        headers = login_as(UserRole.PATIENT, patient_id=1)
        client.get("/appointments", headers=headers)"""
    counter = iter(range(1, 1000))

    def _login_as(role, patient_id=None, doctor_id=None):
        user = add_user(session, role, f"{role.value}{next(counter)}@example.com", patient_id, doctor_id)
        return auth_header(user)

    return _login_as


@pytest.fixture
def cardiology(client):
    """Ein fertig angelegtes Fachgebiet für Tests, die eins brauchen."""
    response = client.post("/specialties", json={"name": "Kardiologie"})
    return response.json()
