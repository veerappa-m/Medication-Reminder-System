"""
Abstract base classes and shared interfaces for the OOP domain model.
Demonstrates Abstraction and Inheritance foundations.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Dict


class BaseEntity(ABC):
    """Abstract base class for all persistent domain entities."""

    def __init__(self, entity_id: int | None = None, created_at: str | None = None) -> None:
        self._id = entity_id
        self._created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    @property
    def id(self) -> int | None:
        return self._id

    @id.setter
    def id(self, value: int | None) -> None:
        if value is not None and value < 0:
            raise ValueError("Entity ID cannot be negative.")
        self._id = value

    @property
    def created_at(self) -> str:
        return self._created_at

    @abstractmethod
    def validate(self) -> None:
        """Validate entity invariants; raise ValueError on invalid state."""

    @abstractmethod
    def to_dict(self) -> Dict[str, Any]:
        """Serialize entity attributes into a plain dictionary."""

    @abstractmethod
    def summary(self) -> str:
        """Return a human-readable single-line summary (polymorphic contract)."""


class Person(BaseEntity):
    """
    Base class representing a person in the system.
    Demonstrates inheritance: User extends Person.
    """

    def __init__(
        self,
        full_name: str,
        email: str = "",
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(entity_id=entity_id, created_at=created_at)
        self._full_name = full_name.strip()
        self._email = email.strip()

    @property
    def full_name(self) -> str:
        return self._full_name

    @full_name.setter
    def full_name(self, value: str) -> None:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty.")
        self._full_name = cleaned

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        self._email = value.strip()

    def validate(self) -> None:
        if not self._full_name:
            raise ValueError("Full name is required.")
        if self._email and "@" not in self._email:
            raise ValueError("Invalid email format.")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self._id,
            "full_name": self._full_name,
            "email": self._email,
            "created_at": self._created_at,
        }

    def summary(self) -> str:
        return f"Person: {self._full_name}"
