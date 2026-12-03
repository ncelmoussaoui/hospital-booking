# Endpunkte für Konten und Login (Schritt 8).
#
#   POST /auth/register  Patient registriert sich selbst (Patient + Konto in einem)
#   POST /auth/token     Login: E-Mail + Passwort -> JWT-Token
#   GET  /auth/me        Wer bin ich? (eigenes Konto)
#   POST /auth/users     Nur Admin: Konto für einen Arzt / Admin / Patienten anlegen
#
# Statuscodes:
#   201 = angelegt · 401 = Login falsch · 403 = keine Berechtigung
#   404 = Patient/Arzt zum Verknüpfen nicht gefunden · 409 = E-Mail/Verknüpfung schon vergeben
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.auth import ADMIN_ONLY, CurrentUser
from app.database import get_session
from app.models import Patient, PatientRegister, Token, User, UserCreate, UserRead, UserRole
from app.routers.doctors import get_doctor_or_404
from app.routers.patients import ensure_insurance_number_is_free, get_patient_or_404
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Login und Konten"])

# Ein Hash, gegen den wir prüfen, wenn es die E-Mail gar nicht gibt. So dauert ein
# Login mit unbekannter E-Mail genauso lange wie mit falschem Passwort – sonst
# könnte ein Angreifer an der Antwortzeit erkennen, welche E-Mails registriert sind.
DUMMY_HASH = hash_password("nur-zum-zeitausgleich")


def normalize_email(email: str) -> str:
    """Max@Example.com und max@example.com sollen dasselbe Konto sein."""
    return email.strip().lower()


def ensure_email_is_free(session: Session, email: str) -> None:
    if session.exec(select(User).where(User.email == email)).first() is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Für diese E-Mail gibt es schon ein Konto")


def save_or_409(session: Session) -> None:
    """Speichern; verstößt etwas gegen eine unique-Regel (z. B. zwei gleichzeitige
    Registrierungen mit derselben E-Mail), gibt es 409 statt eines Absturzes."""
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "E-Mail oder Verknüpfung schon vergeben")


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register_patient(data: PatientRegister, session: Session = Depends(get_session)):
    email = normalize_email(data.email)
    ensure_email_is_free(session, email)
    ensure_insurance_number_is_free(session, data.insurance_number)

    # Patient + Konto zusammen anlegen – entweder beides oder nichts
    patient = Patient.model_validate(data.model_dump(exclude={"password"}) | {"email": email})
    session.add(patient)
    session.flush()  # schickt den Patienten an die DB -> patient.id ist jetzt bekannt
    user = User(
        email=email,
        hashed_password=hash_password(data.password),
        role=UserRole.PATIENT,
        patient_id=patient.id,
    )
    session.add(user)
    save_or_409(session)
    session.refresh(user)
    return user


@router.post("/token", response_model=Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Session = Depends(get_session),
):
    """Login. Das Formularfeld heißt laut OAuth2-Standard "username" –
    hier gehört die E-Mail-Adresse hinein."""
    user = session.exec(select(User).where(User.email == normalize_email(form.username))).first()
    password_ok = verify_password(form.password, user.hashed_password if user else DUMMY_HASH)
    if user is None or not password_ok:
        # Absichtlich dieselbe Meldung für "E-Mail unbekannt" und "Passwort falsch"
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "E-Mail oder Passwort falsch",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=UserRead)
def read_me(user: CurrentUser):
    return user


@router.post(
    "/users", response_model=UserRead, status_code=status.HTTP_201_CREATED, dependencies=[ADMIN_ONLY]
)
def create_user(data: UserCreate, session: Session = Depends(get_session)):
    email = normalize_email(data.email)
    ensure_email_is_free(session, email)
    if data.patient_id is not None:
        get_patient_or_404(session, data.patient_id)
    if data.doctor_id is not None:
        get_doctor_or_404(session, data.doctor_id)

    user = User(
        email=email,
        hashed_password=hash_password(data.password),
        role=data.role,
        patient_id=data.patient_id,
        doctor_id=data.doctor_id,
    )
    session.add(user)
    save_or_409(session)  # z. B. Arzt hat schon ein Konto (unique doctor_id)
    session.refresh(user)
    return user
