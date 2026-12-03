# Endpunkte für Termin-Slots: anlegen, freie Termine suchen, einzeln holen, löschen.
#
# Statuscodes:
#   201 = angelegt · 204 = gelöscht · 404 = Slot oder Arzt nicht gefunden
#   409 = Slot überschneidet sich mit einem anderen / Slot ist schon gebucht
#   422 = ungültige Eingabe (Zeit ohne Zeitzone, Ende vor Anfang, Vergangenheit)
#   401/403 = nicht eingeloggt / keine Berechtigung
#
# Berechtigungen (Schritt 8):
#   Freie Termine ansehen: jeder (auch ohne Login)
#   Anlegen/Löschen: Admin – oder der Arzt selbst, aber nur SEINE Slots
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import AwareDatetime
from sqlmodel import Session, select

from app.auth import forbidden, require_role
from app.database import get_session
from app.models import Appointment, Slot, SlotCreate, SlotRead, SlotStatus, User, UserRole
from app.routers.doctors import get_doctor_or_404

router = APIRouter(prefix="/slots", tags=["Termin-Slots"])


ADMIN_OR_DOCTOR = require_role(UserRole.ADMIN, UserRole.DOCTOR)


def ensure_own_doctor(user: User, doctor_id: int) -> None:
    """Ein Arzt darf nur seine eigenen Slots verwalten -> sonst 403."""
    if user.role == UserRole.DOCTOR and user.doctor_id != doctor_id:
        raise forbidden()


def get_slot_or_404(session: Session, slot_id: int) -> Slot:
    """Holt einen Slot per id oder bricht mit 404 ab."""
    slot = session.get(Slot, slot_id)
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Slot nicht gefunden")
    return slot


def ensure_no_overlap(session: Session, data: SlotCreate) -> None:
    """Ein Arzt kann nicht zwei Termine gleichzeitig haben -> sonst 409.

    Zwei Zeitfenster A und B überschneiden sich genau dann, wenn
        A.start < B.end  UND  A.end > B.start
    Beispiel: 9:00–9:30 und 9:30–10:00 überschneiden sich NICHT (direkt hintereinander ist ok).
    Abgesagte Slots zählen nicht mit."""
    overlapping = session.exec(
        select(Slot).where(
            Slot.doctor_id == data.doctor_id,
            Slot.status != SlotStatus.CANCELLED,
            Slot.start_time < data.end_time,
            Slot.end_time > data.start_time,
        )
    ).first()
    if overlapping is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Überschneidet sich mit Slot {overlapping.id} desselben Arztes",
        )


@router.post("", response_model=SlotRead, status_code=status.HTTP_201_CREATED)
def create_slot(
    data: SlotCreate,
    user: User = Depends(ADMIN_OR_DOCTOR),
    session: Session = Depends(get_session),
):
    ensure_own_doctor(user, data.doctor_id)
    get_doctor_or_404(session, data.doctor_id)
    ensure_no_overlap(session, data)
    slot = Slot.model_validate(data)
    session.add(slot)
    session.commit()
    session.refresh(slot)
    return slot


@router.get("", response_model=list[SlotRead])
def list_slots(
    doctor_id: int | None = None,
    # In der URL heißt der Filter "status"; im Code "slot_status", damit er
    # nicht das importierte Modul `status` (für die Statuscodes) überdeckt.
    slot_status: SlotStatus | None = Query(default=None, alias="status"),
    start_from: AwareDatetime | None = None,
    start_until: AwareDatetime | None = None,
    session: Session = Depends(get_session),
):
    """Freie Termine finden, z. B.:
    /slots?doctor_id=1&status=available&start_from=2027-01-04T00:00:00Z&start_until=2027-01-05T00:00:00Z
    Alle Filter sind optional; Ergebnis ist nach Uhrzeit sortiert."""
    query = select(Slot)
    if doctor_id is not None:
        query = query.where(Slot.doctor_id == doctor_id)
    if slot_status is not None:
        query = query.where(Slot.status == slot_status)
    if start_from is not None:
        query = query.where(Slot.start_time >= start_from)
    if start_until is not None:
        query = query.where(Slot.start_time < start_until)
    return session.exec(query.order_by(Slot.start_time)).all()


@router.get("/{slot_id}", response_model=SlotRead)
def get_slot(slot_id: int, session: Session = Depends(get_session)):
    return get_slot_or_404(session, slot_id)


@router.delete("/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_slot(
    slot_id: int,
    user: User = Depends(ADMIN_OR_DOCTOR),
    session: Session = Depends(get_session),
):
    slot = get_slot_or_404(session, slot_id)
    ensure_own_doctor(user, slot.doctor_id)
    has_appointment = session.exec(
        select(Appointment).where(Appointment.slot_id == slot_id)
    ).first()
    if has_appointment is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Slot ist schon gebucht und kann nicht gelöscht werden",
        )
    session.delete(slot)
    session.commit()
