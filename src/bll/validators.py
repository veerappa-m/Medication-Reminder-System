"""
Procedural input validation functions.
Demonstrates Procedural Programming for form and business-rule validation.
"""

from datetime import datetime
import re
from typing import List, Tuple


class ValidationError(ValueError):
    """Raised when user input fails validation rules."""


def validate_non_empty(value: str, field_name: str) -> str:
    """Validate that a required string field is non-empty after stripping."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty.")
    return cleaned


def validate_username(username: str) -> str:
    """Validate username format (3-30 chars, alphanumeric/underscore/dot)."""
    cleaned = validate_non_empty(username, "Username")
    if not re.fullmatch(r"[A-Za-z0-9_.]{3,30}", cleaned):
        raise ValidationError(
            "Username must be 3-30 characters and use only letters, numbers, '_' or '.'."
        )
    return cleaned


def validate_password(password: str) -> str:
    """Validate password strength (minimum 4 characters)."""
    if not password or len(password) < 4:
        raise ValidationError("Password must be at least 4 characters long.")
    return password


def validate_email(email: str) -> str:
    """Validate optional email address format."""
    cleaned = (email or "").strip()
    if not cleaned:
        return ""
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned):
        raise ValidationError("Please enter a valid email address (e.g., name@example.com).")
    return cleaned


def validate_date_str(date_str: str, field_name: str = "Date") -> str:
    """Validate strict YYYY-MM-DD date string."""
    cleaned = validate_non_empty(date_str, field_name)
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValidationError(f"{field_name} must be a valid date in YYYY-MM-DD format.") from exc
    return cleaned


def validate_duration_days(duration_raw: str | int) -> int:
    """Validate positive integer course duration (1 to 3650 days)."""
    try:
        days = int(str(duration_raw).strip())
    except (ValueError, TypeError) as exc:
        raise ValidationError("Duration must be a whole number of days.") from exc
    if days < 1 or days > 3650:
        raise ValidationError("Duration must be between 1 and 3650 days.")
    return days


def validate_dosage(dosage: str) -> str:
    """
    Validate user-entered prescribed dosage format (must contain a positive number and unit/description,
    e.g., '500 mg', '1 tablet', '5 ml'). Does not recommend dosages.
    """
    cleaned = validate_non_empty(dosage, "Dosage")
    match = re.match(r"^(\d+(?:\.\d+)?)\s*([A-Za-z%]+(?:\s+[A-Za-z]+)*)$", cleaned)
    if not match:
        raise ValidationError(
            "Invalid dosage format. Enter a positive amount and unit (e.g., '500 mg', '1 tablet', '5 ml')."
        )
    amount = float(match.group(1))
    if amount <= 0:
        raise ValidationError("Dosage amount must be greater than zero.")
    return cleaned


def validate_timings(timings_raw: str | List[str]) -> List[str]:
    """Validate one or more daily timings in 24-hour HH:MM format."""
    if isinstance(timings_raw, str):
        parts = [p.strip() for p in timings_raw.split(",") if p.strip()]
    else:
        parts = [str(p).strip() for p in timings_raw if str(p).strip()]

    if not parts:
        raise ValidationError("Enter at least one daily timing in HH:MM format (e.g., 08:00, 20:00).")

    validated: List[str] = []
    for part in parts:
        if not re.fullmatch(r"\d{2}:\d{2}", part):
            raise ValidationError(f"Invalid time '{part}'. Use 24-hour HH:MM format (e.g., 08:00).")
        try:
            datetime.strptime(part, "%H:%M")
        except ValueError as exc:
            raise ValidationError(f"Invalid clock time '{part}'.") from exc
        if part not in validated:
            validated.append(part)

    return sorted(validated)


def validate_course_inputs(
    course_name: str, start_date: str, duration_raw: str | int
) -> Tuple[str, str, int]:
    """Validate all medication course form fields together."""
    name = validate_non_empty(course_name, "Course name")
    start = validate_date_str(start_date, "Start date")
    duration = validate_duration_days(duration_raw)
    return name, start, duration
