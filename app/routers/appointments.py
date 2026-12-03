# Endpunkte für Termine: buchen, auflisten ("Meine Termine"), einzeln holen,
# stornieren und umbuchen.
#
# Statuscodes:
#   200 = ok · 201 = gebucht · 404 = Patient, Slot oder Termin nicht gefunden
#   409 = Slot nicht (mehr) frei / liegt in der Vergangenheit /
#         Termin ist schon storniert oder vorbei
#   422 = ungültige Eingabe (z. B. Umbuchen auf denselben Slot)
#   401/403 = nicht eingeloggt / keine Berechtigung
#
# Berechtigungen (Schritt 8):
#   Admin    -> alles
#   Patient  -> nur EIGENE Termine: buchen, sehen, stornieren, umbuchen
#   Arzt     -> Termine in SEINEN Slots: sehen und stornieren (z. B. wenn er krank ist)
#
# ⭐ Schutz vor Doppelbuchungen – zwei Sicherungen:
#   1. SELECT ... FOR UPDATE: Die Datenbank sperrt die Slot-Zeile, bis die Buchung
#      fertig ist. Kommt gleichzeitig eine zweite Buchung für denselben Slot, muss sie
#      warten – und sieht danach, dass der Slot schon "booked" ist -> 409.
#   2. Partieller Unique-Index (siehe app/models/appointment.py): Pro Slot höchstens
#      EIN nicht-stornierter Termin. Falls trotzdem zwei Buchungen durchrutschen,
#      lehnt die Datenbank die zweite ab (IntegrityError) -> ebenfalls 409.
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.auth import CurrentUser, forbidden, require_role
from app.database import get_session
from app.models import (
    Appointment,
    AppointmentCreate,
    AppointmentRead,
    AppointmentReschedule,
    AppointmentStatus,
    Slot,
    SlotStatus,
    User,
    UserRole,
)
from app.routers.patients import get_patient_or_404

router = APIRouter(prefix="/appointments", tags=["Termine"])

SLOT_TAKEN = "Slot ist nicht mehr frei"


def now() -> datetime:
    return datetime.now(timezone.utc)


def get_appointment_or_404(session: Session, appointment_id: int, lock: bool = False) -> Appointment:
    """Holt einen Termin per id oder bricht mit 404 ab.
    lock=True: Termin-Zeile sperren (FOR UPDATE), damit niemand gleichzeitig
    denselben Termin storniert oder umbucht."""
    query = select(Appointment).where(Appointment.id == appointment_id)
    if lock:
        query = query.with_for_update()
    appointment = session.exec(query).first()
    if appointment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Termin nicht gefunden")
    return appointment


def ensure_can_access(session: Session, user: User, appointment: Appointment, doctor_allowed: bool = True) -> None:
    """Darf dieser Benutzer diesen Termin sehen/ändern? Sonst 403.
    doctor_allowed=False: Ärzte dürfen hier nicht (z. B. beim Umbuchen)."""
    if user.role == UserRole.ADMIN:
        return
    if user.role == UserRole.PATIENT and appointment.patient_id == user.patient_id:
        return
    if doctor_allowed and user.role == UserRole.DOCTOR:
        slot = session.get(Slot, appointment.slot_id)
        if slot.doctor_id == user.doctor_id:
            return
    raise forbidden()


def lock_free_slot(session: Session, slot_id: int) -> Slot:
    """Sicherung 1: Slot holen UND sperren (FOR UPDATE) und prüfen, ob er buchbar ist.
    Die Sperre gilt bis zum commit() bzw. rollback().
    Wird beim Buchen UND beim Umbuchen benutzt."""
    slot = session.exec(select(Slot).where(Slot.id == slot_id).with_for_update()).first()
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot nicht gefunden")
    if slot.status != SlotStatus.AVAILABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, SLOT_TAKEN)
    if slot.start_time <= now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Slot liegt in der Vergangenheit")
    return slot


def ensure_changeable(session: Session, appointment: Appointment) -> Slot:
    """Nur geplante Termine in der Zukunft dürfen storniert oder umgebucht werden.
    Gibt den aktuellen Slot des Termins zurück."""
    if appointment.status != AppointmentStatus.SCHEDULED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"Termin ist '{appointment.status.value}' und kann nicht geändert werden"
        )
    slot = session.get(Slot, appointment.slot_id)
    if slot.start_time <= now():
        raise HTTPException(status.HTTP_409_CONFLICT, "Termin liegt in der Vergangenheit")
    return slot


def commit_or_409(session: Session) -> None:
    """Speichern. Greift Sicherung 2 (Index), wird daraus ein 409 statt eines Absturzes."""
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, SLOT_TAKEN)


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def book_appointment(
    data: AppointmentCreate,
    user: User = Depends(require_role(UserRole.PATIENT, UserRole.ADMIN)),
    session: Session = Depends(get_session),
):
    if user.role == UserRole.PATIENT and data.patient_id != user.patient_id:
        raise forbidden()  # Patienten buchen nur für sich selbst
    get_patient_or_404(session, data.patient_id)
    slot = lock_free_slot(session, data.slot_id)

    appointment = Appointment(patient_id=data.patient_id, slot_id=slot.id)
    slot.status = SlotStatus.BOOKED
    session.add(appointment)
    session.add(slot)
    commit_or_409(session)  # Termin + Slot-Status zusammen speichern, Sperre wird frei
    session.refresh(appointment)
    return appointment


@router.get("", response_model=list[AppointmentRead])
def list_appointments(
    patient_id: int | None = None,
    appointment_status: AppointmentStatus | None = Query(default=None, alias="status"),
    *,
    user: CurrentUser,
    session: Session = Depends(get_session),
):
    """Termine auflisten, z. B. "Meine Termine": /appointments?patient_id=1
    Sortiert nach Termin-Uhrzeit (dafür wird die Slot-Tabelle dazugeholt = JOIN).
    Patienten sehen immer nur ihre eigenen, Ärzte nur die in ihren Slots."""
    query = select(Appointment).join(Slot)
    if user.role == UserRole.PATIENT:
        query = query.where(Appointment.patient_id == user.patient_id)
    elif user.role == UserRole.DOCTOR:
        query = query.where(Slot.doctor_id == user.doctor_id)
    if patient_id is not None:
        query = query.where(Appointment.patient_id == patient_id)
    if appointment_status is not None:
        query = query.where(Appointment.status == appointment_status)
    return session.exec(query.order_by(Slot.start_time)).all()


@router.get("/{appointment_id}", response_model=AppointmentRead)
def get_appointment(appointment_id: int, user: CurrentUser, session: Session = Depends(get_session)):
    appointment = get_appointment_or_404(session, appointment_id)
    ensure_can_access(session, user, appointment)
    return appointment


@router.post("/{appointment_id}/cancel", response_model=AppointmentRead)
def cancel_appointment(appointment_id: int, user: CurrentUser, session: Session = Depends(get_session)):
    """Termin stornieren: Termin bleibt als 'cancelled' im Verlauf,
    der Slot wird wieder frei und kann neu gebucht werden."""
    appointment = get_appointment_or_404(session, appointment_id, lock=True)
    ensure_can_access(session, user, appointment)
    slot = ensure_changeable(session, appointment)

    appointment.status = AppointmentStatus.CANCELLED
    slot.status = SlotStatus.AVAILABLE
    session.add(appointment)
    session.add(slot)
    session.commit()  # beides zusammen – oder gar nichts
    session.refresh(appointment)
    return appointment


@router.post("/{appointment_id}/reschedule", response_model=AppointmentRead)
def reschedule_appointment(
    appointment_id: int,
    data: AppointmentReschedule,
    user: CurrentUser,
    session: Session = Depends(get_session),
):
    """Termin umbuchen auf einen anderen freien Slot (auch bei einem anderen Arzt).
    Der Termin behält seine id; der alte Slot wird frei, der neue belegt.
    Klappt etwas nicht (z. B. neuer Slot schon weg), bleibt ALLES wie vorher."""
    appointment = get_appointment_or_404(session, appointment_id, lock=True)
    ensure_can_access(session, user, appointment, doctor_allowed=False)
    old_slot = ensure_changeable(session, appointment)
    if data.slot_id == old_slot.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Termin ist schon in diesem Slot")
    new_slot = lock_free_slot(session, data.slot_id)

    old_slot.status = SlotStatus.AVAILABLE
    new_slot.status = SlotStatus.BOOKED
    appointment.slot_id = new_slot.id
    session.add_all([old_slot, new_slot, appointment])
    commit_or_409(session)
    session.refresh(appointment)
    return appointment
