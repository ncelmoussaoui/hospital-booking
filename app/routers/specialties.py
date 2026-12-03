# Endpunkte für Fachgebiete: anlegen, auflisten, einzeln holen, ändern, löschen (CRUD).
#
# Statuscodes:
#   201 = angelegt · 204 = gelöscht (ohne Inhalt) · 404 = nicht gefunden
#   409 = Konflikt (Name schon vergeben / noch Ärzte zugeordnet)
#   422 = ungültige Eingabe (prüft FastAPI automatisch anhand der Schemas)
#   401/403 = nicht eingeloggt / kein Admin
#
# Berechtigungen (Schritt 8): Lesen darf jeder (auch ohne Login), ändern nur Admins.
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.auth import ADMIN_ONLY
from app.database import get_session
from app.models import (
    Doctor,
    Specialty,
    SpecialtyCreate,
    SpecialtyRead,
    SpecialtyUpdate,
)

router = APIRouter(prefix="/specialties", tags=["Fachgebiete"])


def get_specialty_or_404(session: Session, specialty_id: int) -> Specialty:
    """Holt ein Fachgebiet per id oder bricht mit 404 ab."""
    specialty = session.get(Specialty, specialty_id)
    if specialty is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fachgebiet nicht gefunden")
    return specialty


def ensure_name_is_free(session: Session, name: str, own_id: int | None = None) -> None:
    """Fachgebiets-Namen müssen eindeutig sein -> sonst 409.
    own_id: beim Ändern darf das Fachgebiet seinen eigenen Namen behalten."""
    existing = session.exec(select(Specialty).where(Specialty.name == name)).first()
    if existing is not None and existing.id != own_id:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Fachgebiet '{name}' gibt es schon")


@router.post(
    "", response_model=SpecialtyRead, status_code=status.HTTP_201_CREATED, dependencies=[ADMIN_ONLY]
)
def create_specialty(data: SpecialtyCreate, session: Session = Depends(get_session)):
    ensure_name_is_free(session, data.name)
    specialty = Specialty.model_validate(data)
    session.add(specialty)
    session.commit()
    session.refresh(specialty)  # holt die neue id aus der DB
    return specialty


@router.get("", response_model=list[SpecialtyRead])
def list_specialties(session: Session = Depends(get_session)):
    return session.exec(select(Specialty).order_by(Specialty.name)).all()


@router.get("/{specialty_id}", response_model=SpecialtyRead)
def get_specialty(specialty_id: int, session: Session = Depends(get_session)):
    return get_specialty_or_404(session, specialty_id)


@router.patch("/{specialty_id}", response_model=SpecialtyRead, dependencies=[ADMIN_ONLY])
def update_specialty(
    specialty_id: int, data: SpecialtyUpdate, session: Session = Depends(get_session)
):
    specialty = get_specialty_or_404(session, specialty_id)
    # exclude_unset: nur die Felder, die der Client wirklich mitgeschickt hat
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes:
        ensure_name_is_free(session, changes["name"], own_id=specialty_id)
    specialty.sqlmodel_update(changes)
    session.add(specialty)
    session.commit()
    session.refresh(specialty)
    return specialty


@router.delete(
    "/{specialty_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[ADMIN_ONLY]
)
def delete_specialty(specialty_id: int, session: Session = Depends(get_session)):
    specialty = get_specialty_or_404(session, specialty_id)
    has_doctors = session.exec(
        select(Doctor).where(Doctor.specialty_id == specialty_id)
    ).first()
    if has_doctors is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Fachgebiet hat noch Ärzte – erst die Ärzte löschen oder umziehen",
        )
    session.delete(specialty)
    session.commit()
