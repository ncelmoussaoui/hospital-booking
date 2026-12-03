# Endpunkte für Patienten: anlegen, auflisten, einzeln holen, ändern, löschen (CRUD).
#
# Statuscodes:
#   201 = angelegt · 204 = gelöscht · 404 = Patient nicht gefunden
#   409 = Versichertennummer schon vergeben / Patient hat schon Termine
#   422 = ungültige Eingabe (z. B. falsche E-Mail, Geburtsdatum in der Zukunft)
#   401/403 = nicht eingeloggt / keine Berechtigung
#
# Berechtigungen (Schritt 8) – Patientendaten sind besonders schützenswert (DSGVO):
#   Admin    -> alles
#   Arzt     -> nur Patienten, die bei IHM einen Termin haben (lesen)
#   Patient  -> nur sich selbst (lesen + ändern)
#   Anlegen: Patienten registrieren sich selbst über POST /auth/register;
#            POST /patients ist nur für Admins (z. B. Anmeldung am Empfang).
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.auth import ADMIN_ONLY, CurrentUser, forbidden, require_role
from app.database import get_session
from app.models import (
    Appointment,
    Patient,
    PatientCreate,
    PatientRead,
    PatientUpdate,
    Slot,
    User,
    UserRole,
)

router = APIRouter(prefix="/patients", tags=["Patienten"])


def get_patient_or_404(session: Session, patient_id: int) -> Patient:
    """Holt einen Patienten per id oder bricht mit 404 ab."""
    patient = session.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Patient nicht gefunden")
    return patient


def ensure_insurance_number_is_free(
    session: Session, insurance_number: str, own_id: int | None = None
) -> None:
    """Versichertennummern müssen eindeutig sein -> sonst 409.
    own_id: beim Ändern darf der Patient seine eigene Nummer behalten."""
    existing = session.exec(
        select(Patient).where(Patient.insurance_number == insurance_number)
    ).first()
    if existing is not None and existing.id != own_id:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Versichertennummer '{insurance_number}' gibt es schon",
        )


def patients_of_doctor(doctor_id: int):
    """Abfrage: alle Patienten mit mindestens einem Termin bei diesem Arzt.
    Patient -> Appointment -> Slot (zwei JOINs); distinct: jeden Patienten nur einmal."""
    return (
        select(Patient)
        .join(Appointment, Appointment.patient_id == Patient.id)
        .join(Slot, Slot.id == Appointment.slot_id)
        .where(Slot.doctor_id == doctor_id)
        .distinct()
    )


def ensure_can_see_patient(session: Session, user: User, patient_id: int) -> None:
    """Darf dieser Benutzer die Daten dieses Patienten sehen? Sonst 403."""
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.PATIENT and user.patient_id == patient_id:
        return
    if user.role == UserRole.DOCTOR:
        query = patients_of_doctor(user.doctor_id).where(Patient.id == patient_id)
        if session.exec(query).first() is not None:
            return
    raise forbidden()


@router.post(
    "", response_model=PatientRead, status_code=status.HTTP_201_CREATED, dependencies=[ADMIN_ONLY]
)
def create_patient(data: PatientCreate, session: Session = Depends(get_session)):
    ensure_insurance_number_is_free(session, data.insurance_number)
    patient = Patient.model_validate(data)
    session.add(patient)
    session.commit()
    session.refresh(patient)
    return patient


@router.get("", response_model=list[PatientRead])
def list_patients(
    user: User = Depends(require_role(UserRole.ADMIN, UserRole.DOCTOR)),
    session: Session = Depends(get_session),
):
    if user.role == UserRole.DOCTOR:
        query = patients_of_doctor(user.doctor_id)  # Arzt: nur eigene Patienten
    else:
        query = select(Patient)
    return session.exec(query.order_by(Patient.last_name, Patient.first_name)).all()


@router.get("/{patient_id}", response_model=PatientRead)
def get_patient(patient_id: int, user: CurrentUser, session: Session = Depends(get_session)):
    patient = get_patient_or_404(session, patient_id)
    ensure_can_see_patient(session, user, patient_id)
    return patient


@router.patch("/{patient_id}", response_model=PatientRead)
def update_patient(
    patient_id: int,
    data: PatientUpdate,
    user: User = Depends(require_role(UserRole.ADMIN, UserRole.PATIENT)),
    session: Session = Depends(get_session),
):
    patient = get_patient_or_404(session, patient_id)
    if user.role == UserRole.PATIENT and user.patient_id != patient_id:
        raise forbidden()  # Patienten dürfen nur ihre eigenen Daten ändern
    changes = data.model_dump(exclude_unset=True)
    # Alle Patientenfelder sind Pflicht -> "null" ist beim Ändern nicht erlaubt
    empty_fields = [name for name, value in changes.items() if value is None]
    if empty_fields:
        raise HTTPException(422, f"Diese Felder dürfen nicht leer sein: {', '.join(empty_fields)}")
    if "insurance_number" in changes:
        ensure_insurance_number_is_free(session, changes["insurance_number"], own_id=patient_id)
    patient.sqlmodel_update(changes)
    session.add(patient)
    session.commit()
    session.refresh(patient)
    return patient


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[ADMIN_ONLY])
def delete_patient(patient_id: int, session: Session = Depends(get_session)):
    patient = get_patient_or_404(session, patient_id)
    has_appointments = session.exec(
        select(Appointment).where(Appointment.patient_id == patient_id)
    ).first()
    if has_appointments is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Patient hat schon Termine und kann nicht gelöscht werden",
        )
    # Hat der Patient ein Login-Konto, wird es mitgelöscht
    account = session.exec(select(User).where(User.patient_id == patient_id)).first()
    if account is not None:
        session.delete(account)
        session.flush()  # Konto zuerst löschen (es verweist auf den Patienten)
    session.delete(patient)
    session.commit()
