"""
MedicationCourse model representing a prescribed course of treatment.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict

from src.models.base import BaseEntity


class MedicationCourse(BaseEntity):
    """Represents a medication course with start date, duration, and active/completed status."""

    def __init__(
        self,
        user_id: int,
        course_name: str,
        start_date: str,
        duration_days: int,
        description: str = "",
        status: str | None = None,
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        self._user_id = user_id
        self._course_name = course_name.strip()
        self._start_date = start_date.strip()
        self._duration_days = int(duration_days)
        self._description = description.strip()
        self._status = status

    @property
    def user_id(self) -> int:
        return self._user_id

    @property
    def course_name(self) -> str:
        return self._course_name

    @course_name.setter
    def course_name(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Course name cannot be empty.")
        self._course_name = cleaned

    @property
    def start_date(self) -> str:
        return self._start_date

    @start_date.setter
    def start_date(self, value: str) -> None:
        datetime.strptime(value.strip(), "%Y-%m-%d")
        self._start_date = value.strip()

    @property
    def duration_days(self) -> int:
        return self._duration_days

    @duration_days.setter
    def duration_days(self, value: int) -> None:
        days = int(value)
        if days <= 0:
            raise ValueError("Duration must be at least 1 day.")
        self._duration_days = days

    @property
    def description(self) -> str:
        return self._description

    @description.setter
    def description(self, value: str) -> None:
        self._description = value.strip()

    @property
    def start_date_obj(self) -> date:
        return datetime.strptime(self._start_date, "%Y-%m-%d").date()

    @property
    def end_date_obj(self) -> date:
        return self.start_date_obj + timedelta(days=self._duration_days - 1)

    @property
    def end_date(self) -> str:
        return self.end_date_obj.strftime("%Y-%m-%d")

    @property
    def status(self) -> str:
        """Compute current status dynamically based on today's date unless explicitly Completed."""
        if self._status == "Completed":
            return "Completed"
        today = date.today()
        if today > self.end_date_obj:
            return "Completed"
        return "Active"

    def is_active(self, on_date: date | None = None) -> bool:
        target = on_date or date.today()
        return self.start_date_obj <= target <= self.end_date_obj and self.status == "Active"

    def validate(self) -> None:
        if not self._course_name:
            raise ValueError("Course name is required.")
        try:
            datetime.strptime(self._start_date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Start date must be in YYYY-MM-DD format.") from exc
        if self._duration_days <= 0 or self._duration_days > 3650:
            raise ValueError("Duration must be between 1 and 3650 days.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "user_id": self._user_id,
            "course_name": self._course_name,
            "start_date": self._start_date,
            "duration_days": self._duration_days,
            "end_date": self.end_date,
            "description": self._description,
            "status": self.status,
            "created_at": self._created_at,
        }

    def summary(self) -> str:
        return f"Course: {self._course_name} ({self._start_date} to {self.end_date}, {self.status})"
