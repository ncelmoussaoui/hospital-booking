# Endpunkte für Ärzte: anlegen, auflisten (optional nach Fachgebiet gefiltert),
# einzeln holen, ändern, löschen (CRUD).
#
# Statuscodes:
#   201 = angelegt · 204 = gelöscht · 404 = Arzt oder Fachgebiet nicht gefunden
#   409 = Arzt hat schon Termin-Slots und kann nicht gelöscht werden
#   401/403 = nicht eingeloggt / kein Admin
#
# Berechtigungen (Schritt 8): Lesen darf jeder (auch ohne Login), ändern nur Admins.
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.auth import ADMIN_ONLY
from app.database import get_session
from app.models import Doctor, DoctorCreate, DoctorRead, DoctorUpdate, Slot, User
from app.routers.specialties import get_specialty_or_404

router = APIRouter(prefix="/doctors", tags=["Ärzte"])


def get_doctor_or_404(session: Session, doctor_id: int) -> Doctor:
    """Holt einen Arzt per id oder bricht mit 404 ab."""
    doctor = session.get(Doctor, doctor_id)
    if doctor is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Arzt nicht gefunden")
    return doctor


@router.post(
    "", response_model=DoctorRead, status_code=status.HTTP_201_CREATED, dependencies=[ADMIN_ONLY]
)
def create_doctor(data: DoctorCreate, session: Session = Depends(get_session)):
    # Gibt es das Fachgebiet überhaupt? Sonst 404 (statt eines DB-Fehlers).
    get_specialty_or_404(session, data.specialty_id)
    doctor = Doctor.model_validate(data)
    session.add(doctor)
    session.commit()
    session.refresh(doctor)
    return doctor


@router.get("", response_model=list[DoctorRead])
def list_doctors(specialty_id: int | None = None, session: Session = Depends(get_session)):
    # specialty_id ist ein optionaler Query-Parameter: /doctors?specialty_id=1
    query = select(Doctor)
    if specialty_id is not None:
        query = query.where(Doctor.specialty_id == specialty_id)
    return session.exec(query.order_by(Doctor.last_name, Doctor.first_name)).all()


@router.get("/{doctor_id}", response_model=DoctorRead)
def get_doctor(doctor_id: int, session: Session = Depends(get_session)):
    return get_doctor_or_404(session, doctor_id)


@router.patch("/{doctor_id}", response_model=DoctorRead, dependencies=[ADMIN_ONLY])
def update_doctor(doctor_id: int, data: DoctorUpdate, session: Session = Depends(get_session)):
    doctor = get_doctor_or_404(session, doctor_id)
    changes = data.model_dump(exclude_unset=True)
    if changes.get("specialty_id") is not None:
        get_specialty_or_404(session, changes["specialty_id"])
    elif "specialty_id" in changes:
        # specialty_id: null ist nicht erlaubt – jeder Arzt braucht ein Fachgebiet
        raise HTTPException(422, "specialty_id darf nicht leer sein")
    doctor.sqlmodel_update(changes)
    session.add(doctor)
    session.commit()
    session.refresh(doctor)
    return doctor


@router.delete("/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[ADMIN_ONLY])
def delete_doctor(doctor_id: int, session: Session = Depends(get_session)):
    doctor = get_doctor_or_404(session, doctor_id)
    has_slots = session.exec(select(Slot).where(Slot.doctor_id == doctor_id)).first()
    if has_slots is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Arzt hat schon Termin-Slots und kann nicht gelöscht werden",
        )
    # Hat der Arzt ein Login-Konto, wird es mitgelöscht
    account = session.exec(select(User).where(User.doctor_id == doctor_id)).first()
    if account is not None:
        session.delete(account)
        session.flush()  # Konto zuerst löschen (es verweist auf den Arzt)
    session.delete(doctor)
    session.commit()
