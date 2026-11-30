# Zentrale Export-Datei für das models-Paket: bündelt alle Models + Enums.
# Erlaubt sauberen Import: `from app.models import Patient, Slot, ...`
# __all__ steuert, was bei `from app.models import *` exportiert wird (und für IDEs/Autocomplete).
from .patient import Patient
from .doctor import Doctor
from .slot import Slot, SlotStatus
from .appointment import Appointment, AppointmentStatus

__all__ = [
    "Patient", 
    "Doctor", 
    "Slot", 
    "SlotStatus", 
    "Appointment", 
    "AppointmentStatus"
]