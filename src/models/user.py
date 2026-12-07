"""
User model extending Person.
Demonstrates Inheritance, Encapsulation (salted PBKDF2 password hashing),
and Polymorphism (overriding validate, to_dict, summary).
"""

import hashlib
import hmac
import os
from typing import Any, Dict

from src.models.base import Person


class User(Person):
    """Represents an authenticated application user."""

    def __init__(
        self,
        username: str,
        full_name: str,
        email: str = "",
        password_hash: str = "",
        salt: str = "",
        entity_id: int | None = None,
        created_at: str | None = None,
    ) -> None:
        super().__init__(full_name=full_name, email=email, entity_id=entity_id, created_at=created_at)
        self._username = username.strip()
        self._password_hash = password_hash
        self._salt = salt

    @property
    def username(self) -> str:
        return self._username

    @username.setter
    def username(self, value: str) -> None:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Username must be at least 3 characters.")
        self._username = cleaned

    @property
    def password_hash(self) -> str:
        return self._password_hash

    @property
    def salt(self) -> str:
        return self._salt

    def set_password(self, raw_password: str) -> None:
        """Hash and store password securely using PBKDF2-HMAC-SHA256 with a random salt."""
        if not raw_password or len(raw_password) < 4:
            raise ValueError("Password must be at least 4 characters long.")
        salt_bytes = os.urandom(16)
        self._salt = salt_bytes.hex()
        self._password_hash = self._compute_hash(raw_password, salt_bytes)

    def verify_password(self, raw_password: str) -> bool:
        """Verify raw password against stored PBKDF2 hash in constant time."""
        if not self._password_hash or not self._salt:
            return False
        salt_bytes = bytes.fromhex(self._salt)
        candidate = self._compute_hash(raw_password, salt_bytes)
        return hmac.compare_digest(candidate, self._password_hash)

    @staticmethod
    def _compute_hash(raw_password: str, salt_bytes: bytes) -> str:
        derived = hashlib.pbkdf2_hmac("sha256", raw_password.encode("utf-8"), salt_bytes, 100_000)
        return derived.hex()

    def validate(self) -> None:
        super().validate()
        if len(self._username) < 3:
            raise ValueError("Username must be at least 3 characters long.")
        if " " in self._username:
            raise ValueError("Username cannot contain spaces.")
        if not self._password_hash:
            raise ValueError("Password hash is missing.")

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "username": self._username,
                "password_hash": self._password_hash,
                "salt": self._salt,
            }
        )
        return data

    def summary(self) -> str:
        return f"User(@{self._username} - {self._full_name})"
