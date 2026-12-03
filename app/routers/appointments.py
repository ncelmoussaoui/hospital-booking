# Endpunkte für Termine: buchen, auflisten ("Meine Termine"), einzeln holen.
# Stornieren und Umbuchen kommen in Schritt 7.
#
# Statuscodes:
#   201 = gebucht · 404 = Patient, Slot oder Termin nicht gefunden
#   409 = Slot ist nicht (mehr) frei oder liegt in der Vergangenheit
#
# ⭐ Schutz vor Doppelbuchungen – zwei Sicherungen:
#   1. SELECT ... FOR UPDATE: Die Datenbank sperrt die Slot-Zeile, bis die Buchung
#      fertig ist. Kommt gleichzeitig eine zweite Buchung für denselben Slot, muss sie
#      warten – und sieht danach, dass der Slot schon "booked" ist -> 409.
#   2. unique auf appointment.slot_id: Falls trotzdem zwei Buchungen durchrutschen,
#      lehnt die Datenbank die zweite ab (IntegrityError) -> ebenfalls 409.
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.models import (
    Appointment,
    AppointmentCreate,
    AppointmentRead,
    AppointmentStatus,
    Slot,
    SlotStatus,
)
from app.routers.patients import get_patient_or_404

router = APIRouter(prefix="/appointments", tags=["Termine"])

SLOT_TAKEN = "Slot ist nicht mehr frei"


def get_appointment_or_404(session: Session, appointment_id: int) -> Appointment:
    """Holt einen Termin per id oder bricht mit 404 ab."""
    appointment = session.get(Appointment, appointment_id)
    if appointment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Termin nicht gefunden")
    return appointment


@router.post("", response_model=AppointmentRead, status_code=status.HTTP_201_CREATED)
def book_appointment(data: AppointmentCreate, session: Session = Depends(get_session)):
    get_patient_or_404(session, data.patient_id)

    # Sicherung 1: Slot holen UND sperren (FOR UPDATE).
    # Die Sperre gilt bis zum commit() bzw. rollback() weiter unten.
    slot = session.exec(select(Slot).where(Slot.id == data.slot_id).with_for_update()).first()
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot nicht gefunden")
    if slot.status != SlotStatus.AVAILABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, SLOT_TAKEN)
    if slot.start_time <= datetime.now(timezone.utc):
        raise HTTPException(status.HTTP_409_CONFLICT, "Slot liegt in der Vergangenheit")

    appointment = Appointment(patient_id=data.patient_id, slot_id=data.slot_id)
    slot.status = SlotStatus.BOOKED
    session.add(appointment)
    session.add(slot)
    try:
        session.commit()  # Termin + Slot-Status zusammen speichern, Sperre wird frei
    except IntegrityError:
        # Sicherung 2 hat gegriffen: Es gibt schon einen Termin für diesen Slot
        session.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, SLOT_TAKEN)
    session.refresh(appointment)
    return appointment


@router.get("", response_model=list[AppointmentRead])
def list_appointments(
    patient_id: int | None = None,
    appointment_status: AppointmentStatus | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
):
    """Termine auflisten, z. B. "Meine Termine": /appointments?patient_id=1
    Sortiert nach Termin-Uhrzeit (dafür wird die Slot-Tabelle dazugeholt = JOIN)."""
    query = select(Appointment).join(Slot)
    if patient_id is not None:
        query = query.where(Appointment.patient_id == patient_id)
    if appointment_status is not None:
        query = query.where(Appointment.status == appointment_status)
    return session.exec(query.order_by(Slot.start_time)).all()


@router.get("/{appointment_id}", response_model=AppointmentRead)
def get_appointment(appointment_id: int, session: Session = Depends(get_session)):
    return get_appointment_or_404(session, appointment_id)
