"""
Reminder model representing a scheduled dose reminder and its lifecycle state.
"""

from datetime import datetime, timedelta
from typing import Any, Dict

from src.models.base import BaseEntity


VALID_REMINDER_STATUSES = ("Pending", "Taken", "Skipped", "Missed", "Snoozed")


class Reminder(BaseEntity):
    """Represents a scheduled medication reminder with Taken, Skip, Snooze, and Missed states."""

    def __init__(
        self,
        medicine_id: int,
        user_id: int,
        medicine_name: str,
        dosage: str,
        scheduled_date: str,
        scheduled_time: str,
        status: str = "Pending",
        snooze_until: str | None = None,
        instructions: str = "",
        course_name: str = "",
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        self._medicine_id = medicine_id
        self._user_id = user_id
        self._medicine_name = medicine_name
        self._dosage = dosage
        self._scheduled_date = scheduled_date
        self._scheduled_time = scheduled_time
        self._status = status if status in VALID_REMINDER_STATUSES else "Pending"
        self._snooze_until = snooze_until
        self._instructions = instructions
        self._course_name = course_name

    @property
    def medicine_id(self) -> int:
        return self._medicine_id

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def medicine_name(self) -> str:
        return self._medicine_name

    @property
    def dosage(self) -> str:
        return self._dosage

    @property
    def scheduled_date(self) -> str:
        return self._scheduled_date

    @property
    def scheduled_time(self) -> str:
        return self._scheduled_time

    @property
    def scheduled_datetime(self) -> datetime:
        return datetime.strptime(f"{self._scheduled_date} {self._scheduled_time}", "%Y-%m-%d %H:%M")

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        if value not in VALID_REMINDER_STATUSES:
            raise ValueError(f"Invalid status '{value}'.")
        self._status = value

    @property
    def snooze_until(self) -> str | None:
        return self._snooze_until

    @property
    def instructions(self) -> str:
        return self._instructions

    @property
    def course_name(self) -> str:
        return self._course_name

    def snooze(self, minutes: int = 10, now: datetime | None = None) -> str:
        """Snooze the reminder for the given number of minutes (default 10)."""
        base_time = now or datetime.now()
        target = base_time + timedelta(minutes=minutes)
        self._snooze_until = target.strftime("%Y-%m-%d %H:%M:%S")
        self._status = "Snoozed"
        return self._snooze_until

    def is_due(self, now: datetime | None = None, missed_grace_minutes: int = 30) -> bool:
        """
        Return True if the reminder is due right now (within [scheduled_time, scheduled_time + grace])
        or if a Snoozed reminder's snooze_until time has arrived.
        """
        current = now or datetime.now()
        if self._status == "Pending":
            sched = self.scheduled_datetime
            return sched <= current <= (sched + timedelta(minutes=missed_grace_minutes))
        if self._status == "Snoozed" and self._snooze_until:
            snooze_dt = datetime.strptime(self._snooze_until, "%Y-%m-%d %H:%M:%S")
            return snooze_dt <= current <= (snooze_dt + timedelta(minutes=missed_grace_minutes))
        return False

    def is_overdue_missed(self, now: datetime | None = None, missed_grace_minutes: int = 30) -> bool:
        """Return True if a Pending or Snoozed reminder has passed its grace window."""
        current = now or datetime.now()
        if self._status == "Pending":
            return current > (self.scheduled_datetime + timedelta(minutes=missed_grace_minutes))
        if self._status == "Snoozed" and self._snooze_until:
            snooze_dt = datetime.strptime(self._snooze_until, "%Y-%m-%d %H:%M:%S")
            return current > (snooze_dt + timedelta(minutes=missed_grace_minutes))
        return False

    def validate(self) -> None:
        datetime.strptime(self._scheduled_date, "%Y-%m-%d")
        datetime.strptime(self._scheduled_time, "%H:%M")
        if self._status not in VALID_REMINDER_STATUSES:
            raise ValueError(f"Unsupported reminder status: {self._status}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "medicine_id": self._medicine_id,
            "user_id": self._user_id,
            "medicine_name": self._medicine_name,
            "dosage": self._dosage,
            "scheduled_date": self._scheduled_date,
            "scheduled_time": self._scheduled_time,
            "status": self._status,
            "snooze_until": self._snooze_until,
            "instructions": self._instructions,
            "course_name": self._course_name,
            "created_at": self._created_at,
        }

    def summary(self) -> str:
        return (
            f"Reminder: {self._medicine_name} ({self._dosage}) "
            f"on {self._scheduled_date} at {self._scheduled_time} [{self._status}]"
        )
