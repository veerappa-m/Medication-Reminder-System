"""
MedicationHistory model representing an immutable audit log of a medication action.
"""

from typing import Any, Dict

from src.models.base import BaseEntity


class MedicationHistory(BaseEntity):
    """Represents a recorded medication action (Taken, Skipped, Missed, Snoozed)."""

    def __init__(
        self,
        user_id: int,
        schedule_id: int,
        medicine_id: int,
        medicine_name: str,
        dosage: str,
        action: str,
        action_time: str,
        scheduled_date: str,
        scheduled_time: str,
        notes: str = "",
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        self._user_id = user_id
        self._schedule_id = schedule_id
        self._medicine_id = medicine_id
        self._medicine_name = medicine_name
        self._dosage = dosage
        self._action = action
        self._action_time = action_time
        self._scheduled_date = scheduled_date
        self._scheduled_time = scheduled_time
        self._notes = notes

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def schedule_id(self) -> int:
        return self._schedule_id

    @property
    def medicine_id(self) -> int:
        return self._medicine_id

    @property
    def medicine_name(self) -> str:
        return self._medicine_name

    @property
    def dosage(self) -> str:
        return self._dosage

    @property
    def action(self) -> str:
        return self._action

    @property
    def action_time(self) -> str:
        return self._action_time

    @property
    def scheduled_date(self) -> str:
        return self._scheduled_date

    @property
    def scheduled_time(self) -> str:
        return self._scheduled_time

    @property
    def notes(self) -> str:
        return self._notes

    def validate(self) -> None:
        if self._action not in ("Taken", "Skipped", "Missed", "Snoozed"):
            raise ValueError(f"Invalid history action '{self._action}'.")
        if not self._medicine_name:
            raise ValueError("Medicine name is required in history record.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "user_id": self._user_id,
            "schedule_id": self._schedule_id,
            "medicine_id": self._medicine_id,
            "medicine_name": self._medicine_name,
            "dosage": self._dosage,
            "action": self._action,
            "action_time": self._action_time,
            "scheduled_date": self._scheduled_date,
            "scheduled_time": self._scheduled_time,
            "notes": self._notes,
            "created_at": self._created_at,
        }

    def summary(self) -> str:
        return (
            f"History: {self._medicine_name} ({self._dosage}) - "
            f"{self._action} at {self._action_time}"
        )
