"""
Medicine model representing an individual prescribed medicine inside a course.
"""

from datetime import datetime
from typing import Any, Dict, List

from src.models.base import BaseEntity


class Medicine(BaseEntity):
    """Represents a medicine with dosage, frequency, daily timings, and optional instructions."""

    def __init__(
        self,
        course_id: int,
        medicine_name: str,
        dosage: str,
        frequency: str,
        daily_timings: List[str] | str,
        instructions: str = "",
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        self._course_id = course_id
        self._medicine_name = medicine_name.strip()
        self._dosage = dosage.strip()
        self._frequency = frequency.strip()
        self._daily_timings = self._normalize_timings(daily_timings)
        self._instructions = instructions.strip()

    @staticmethod
    def _normalize_timings(timings: List[str] | str) -> List[str]:
        if isinstance(timings, str):
            raw_list = [t.strip() for t in timings.split(",") if t.strip()]
        else:
            raw_list = [str(t).strip() for t in timings if str(t).strip()]
        return sorted(list(dict.fromkeys(raw_list)))

    @property
    def course_id(self) -> int:
        return self._course_id

    @property
    def medicine_name(self) -> str:
        return self._medicine_name

    @medicine_name.setter
    def medicine_name(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Medicine name cannot be empty.")
        self._medicine_name = cleaned

    @property
    def dosage(self) -> str:
        return self._dosage

    @dosage.setter
    def dosage(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Dosage cannot be empty.")
        self._dosage = cleaned

    @property
    def frequency(self) -> str:
        return self._frequency

    @frequency.setter
    def frequency(self, value: str) -> None:
        self._frequency = value.strip()

    @property
    def daily_timings(self) -> List[str]:
        return list(self._daily_timings)

    @daily_timings.setter
    def daily_timings(self, value: List[str] | str) -> None:
        self._daily_timings = self._normalize_timings(value)

    @property
    def daily_timings_str(self) -> str:
        return ", ".join(self._daily_timings)

    @property
    def instructions(self) -> str:
        return self._instructions

    @instructions.setter
    def instructions(self, value: str) -> None:
        self._instructions = value.strip()

    def validate(self) -> None:
        if not self._medicine_name:
            raise ValueError("Medicine name is required.")
        if not self._dosage:
            raise ValueError("Dosage is required.")
        if not self._frequency:
            raise ValueError("Frequency is required.")
        if not self._daily_timings:
            raise ValueError("At least one daily timing (HH:MM) is required.")
        for t in self._daily_timings:
            try:
                datetime.strptime(t, "%H:%M")
            except ValueError as exc:
                raise ValueError(f"Invalid timing '{t}'. Use 24-hour HH:MM format (e.g., 08:00).") from exc

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "course_id": self._course_id,
            "medicine_name": self._medicine_name,
            "dosage": self._dosage,
            "frequency": self._frequency,
            "daily_timings": self.daily_timings_str,
            "instructions": self._instructions,
            "created_at": self._created_at,
        }

    def summary(self) -> str:
        return f"Medicine: {self._medicine_name} ({self._dosage}) at {self.daily_timings_str}"
