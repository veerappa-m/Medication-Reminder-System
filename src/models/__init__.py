"""Domain model exports and polymorphic helper."""

from src.models.base import BaseEntity, Person
from src.models.course import MedicationCourse
from src.models.history import MedicationHistory
from src.models.medicine import Medicine
from src.models.reminder import Reminder, VALID_REMINDER_STATUSES
from src.models.user import User


def format_entity_summary(entity: BaseEntity) -> str:
    """Polymorphic helper accepting any BaseEntity subclass and calling its summary()."""
    return entity.summary()


__all__ = [
    "BaseEntity",
    "Person",
    "User",
    "MedicationCourse",
    "Medicine",
    "Reminder",
    "MedicationHistory",
    "VALID_REMINDER_STATUSES",
    "format_entity_summary",
]
