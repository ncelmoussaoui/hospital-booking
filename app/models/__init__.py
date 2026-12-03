# Zentrale Export-Datei für das models-Paket: bündelt alle Models + Enums.
# Erlaubt sauberen Import: `from app.models import Patient, Slot, ...`
# __all__ steuert, was bei `from app.models import *` exportiert wird (und für IDEs/Autocomplete).
# Wichtig: Alembic importiert dieses Paket – nur Tabellen, die hier stehen, kennt es.
from .specialty import Specialty, SpecialtyCreate, SpecialtyRead, SpecialtyUpdate
from .patient import Patient, PatientCreate, PatientRead, PatientUpdate
from .doctor import Doctor, DoctorCreate, DoctorRead, DoctorUpdate
from .slot import Slot, SlotCreate, SlotRead, SlotStatus
from .appointment import (
    Appointment,
    AppointmentCreate,
    AppointmentRead,
    AppointmentReschedule,
    AppointmentStatus,
)
from .user import PatientRegister, Token, User, UserCreate, UserRead, UserRole

__all__ = [
    "Specialty",
    "SpecialtyCreate",
    "SpecialtyRead",
    "SpecialtyUpdate",
    "Patient",
    "PatientCreate",
    "PatientRead",
    "PatientUpdate",
    "Doctor",
    "DoctorCreate",
    "DoctorRead",
    "DoctorUpdate",
    "Slot",
    "SlotCreate",
    "SlotRead",
    "SlotStatus",
    "Appointment",
    "AppointmentCreate",
    "AppointmentRead",
    "AppointmentReschedule",
    "AppointmentStatus",
    "User",
    "UserRole",
    "UserRead",
    "UserCreate",
    "PatientRegister",
    "Token",
]
