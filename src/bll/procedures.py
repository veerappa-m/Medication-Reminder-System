"""
Procedural Business Logic Layer (BLL).
Provides modular procedural functions for user accounts, courses, medicines,
schedule generation, dose recording, statistics, and report generation.
"""

import csv
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from src.bll.functional_utils import (
    calculate_adherence_percentage,
    compute_status_counts,
    compute_weekly_adherence_series,
    sort_schedules_chronologically,
)
from src.bll.validators import (
    ValidationError,
    validate_course_inputs,
    validate_dosage,
    validate_email,
    validate_non_empty,
    validate_password,
    validate_timings,
    validate_username,
)
from src.dal.database_manager import DatabaseManager, DuplicateRecordError
from src.models import (
    MedicationCourse,
    MedicationHistory,
    Medicine,
    Reminder,
    User,
)


# ------------------------------------------------------------------
# User Management Procedures
# ------------------------------------------------------------------
def register_user(
    db: DatabaseManager,
    username: str,
    full_name: str,
    password: str,
    email: str = "",
) -> User:
    """Validate registration details, hash password, and persist a new User."""
    clean_username = validate_username(username)
    clean_name = validate_non_empty(full_name, "Full name")
    clean_password = validate_password(password)
    clean_email = validate_email(email)

    existing = db.get_user_by_username(clean_username)
    if existing is not None:
        raise DuplicateRecordError(f"Username '{clean_username}' is already taken.")

    user = User(username=clean_username, full_name=clean_name, email=clean_email)
    user.set_password(clean_password)
    return db.create_user(user)


def authenticate_user(db: DatabaseManager, username: str, password: str) -> User:
    """Validate login credentials and return the authenticated User."""
    clean_username = validate_non_empty(username, "Username")
    if not password:
        raise ValidationError("Password cannot be empty.")

    user = db.get_user_by_username(clean_username)
    if user is None or not user.verify_password(password):
        raise ValidationError("Invalid username or password.")
    return user


# ------------------------------------------------------------------
# Medication Course Procedures
# ------------------------------------------------------------------
def add_course(
    db: DatabaseManager,
    user_id: int,
    course_name: str,
    start_date: str,
    duration_days: str | int,
    description: str = "",
) -> MedicationCourse:
    """Create and persist a validated medication course."""
    name, start, duration = validate_course_inputs(course_name, start_date, duration_days)
    course = MedicationCourse(
        user_id=user_id,
        course_name=name,
        start_date=start,
        duration_days=duration,
        description=description,
    )
    return db.create_course(course)


def update_course_record(
    db: DatabaseManager,
    user_id: int,
    course_id: int,
    course_name: str,
    start_date: str,
    duration_days: str | int,
    description: str = "",
    status: Optional[str] = None,
) -> MedicationCourse:
    """Update an existing medication course and regenerate future schedules for its medicines."""
    existing = db.get_course_by_id(course_id)
    if existing is None or existing.user_id != user_id:
        raise ValidationError("Course not found.")

    name, start, duration = validate_course_inputs(course_name, start_date, duration_days)
    updated = MedicationCourse(
        entity_id=course_id,
        user_id=user_id,
        course_name=name,
        start_date=start,
        duration_days=duration,
        description=description,
        status=status,
        created_at=existing.created_at,
    )
    db.update_course(updated)

    # Regenerate schedules for all medicines inside this course
    for med in db.get_medicines_by_course(course_id):
        generate_schedules_for_medicine(db, med, updated)
    return updated


def delete_course_record(db: DatabaseManager, user_id: int, course_id: int) -> None:
    """Delete a medication course and cascade-remove its medicines and schedules."""
    existing = db.get_course_by_id(course_id)
    if existing is None or existing.user_id != user_id:
        raise ValidationError("Course not found.")
    db.delete_course(course_id, user_id)


# ------------------------------------------------------------------
# Medicine & Schedule Generation Procedures
# ------------------------------------------------------------------
def generate_schedules_for_medicine(
    db: DatabaseManager,
    medicine: Medicine,
    course: MedicationCourse,
) -> int:
    """
    Generate MedicationSchedules rows for every day in the course duration
    and every daily timing of the medicine. Returns number of newly inserted rows.
    """
    if medicine.id is None:
        raise ValidationError("Medicine must be saved before generating schedules.")

    today_str = date.today().strftime("%Y-%m-%d")
    db.clear_future_pending_schedules(medicine.id, today_str)

    created_count = 0
    start_dt = course.start_date_obj
    for offset in range(course.duration_days):
        sched_date = (start_dt + timedelta(days=offset)).strftime("%Y-%m-%d")
        for timing in medicine.daily_timings:
            inserted_id = db.insert_schedule_if_missing(
                medicine_id=medicine.id,
                user_id=course.user_id,
                scheduled_date=sched_date,
                scheduled_time=timing,
                status="Pending",
            )
            if inserted_id is not None:
                created_count += 1
    return created_count


def add_medicine(
    db: DatabaseManager,
    user_id: int,
    course_id: int,
    medicine_name: str,
    dosage: str,
    frequency: str,
    daily_timings: str | List[str],
    instructions: str = "",
) -> Medicine:
    """Validate and add a medicine to a course, then generate its scheduled doses."""
    course = db.get_course_by_id(course_id)
    if course is None or course.user_id != user_id:
        raise ValidationError("Selected medication course was not found.")

    clean_name = validate_non_empty(medicine_name, "Medicine name")
    clean_dosage = validate_dosage(dosage)
    clean_freq = validate_non_empty(frequency, "Frequency")
    timings = validate_timings(daily_timings)

    medicine = Medicine(
        course_id=course_id,
        medicine_name=clean_name,
        dosage=clean_dosage,
        frequency=clean_freq,
        daily_timings=timings,
        instructions=instructions,
    )
    saved = db.create_medicine(medicine)
    generate_schedules_for_medicine(db, saved, course)
    return saved


def update_medicine_record(
    db: DatabaseManager,
    user_id: int,
    medicine_id: int,
    medicine_name: str,
    dosage: str,
    frequency: str,
    daily_timings: str | List[str],
    instructions: str = "",
) -> Medicine:
    """Update medicine details and refresh future pending schedules."""
    existing = db.get_medicine_by_id(medicine_id)
    if existing is None:
        raise ValidationError("Medicine not found.")
    course = db.get_course_by_id(existing.course_id)
    if course is None or course.user_id != user_id:
        raise ValidationError("Unauthorized medicine update.")

    clean_name = validate_non_empty(medicine_name, "Medicine name")
    clean_dosage = validate_dosage(dosage)
    clean_freq = validate_non_empty(frequency, "Frequency")
    timings = validate_timings(daily_timings)

    updated = Medicine(
        entity_id=medicine_id,
        course_id=existing.course_id,
        medicine_name=clean_name,
        dosage=clean_dosage,
        frequency=clean_freq,
        daily_timings=timings,
        instructions=instructions,
        created_at=existing.created_at,
    )
    db.update_medicine(updated)
    generate_schedules_for_medicine(db, updated, course)
    return updated


def delete_medicine_record(db: DatabaseManager, user_id: int, medicine_id: int) -> None:
    """Delete a medicine after verifying course ownership."""
    existing = db.get_medicine_by_id(medicine_id)
    if existing is None:
        raise ValidationError("Medicine not found.")
    course = db.get_course_by_id(existing.course_id)
    if course is None or course.user_id != user_id:
        raise ValidationError("Unauthorized medicine deletion.")
    db.delete_medicine(medicine_id)


# ------------------------------------------------------------------
# Medication Action & Reminder Procedures
# ------------------------------------------------------------------
def record_medication_action(
    db: DatabaseManager,
    user_id: int,
    schedule_id: int,
    action: str,
    snooze_minutes: int = 10,
    notes: str = "",
    now: Optional[datetime] = None,
) -> Reminder:
    """
    Record Taken, Skipped, Snoozed (10 min), or Missed for a scheduled dose.
    Prevents duplicate final actions (e.g., marking an already Taken/Skipped/Missed dose again).
    """
    if action not in ("Taken", "Skipped", "Snoozed", "Missed"):
        raise ValidationError(f"Unsupported medication action: {action}")

    reminder = db.get_schedule_by_id(schedule_id)
    if reminder is None or reminder.user_id != user_id:
        raise ValidationError("Scheduled dose not found.")

    # Prevent duplicate medication actions once finalized
    if reminder.status in ("Taken", "Skipped", "Missed"):
        raise ValidationError(
            f"Action already recorded: '{reminder.medicine_name}' ({reminder.scheduled_time}) "
            f"is already marked as {reminder.status}."
        )

    current_dt = now or datetime.now()
    action_time_str = current_dt.strftime("%Y-%m-%d %H:%M:%S")

    snooze_until: Optional[str] = None
    if action == "Snoozed":
        snooze_until = reminder.snooze(minutes=snooze_minutes, now=current_dt)
        if not notes:
            notes = f"Snoozed for {snooze_minutes} minutes until {snooze_until[11:16]}"
    else:
        reminder.status = action

    db.update_schedule_status(schedule_id, reminder.status, snooze_until)

    history_entry = MedicationHistory(
        user_id=user_id,
        schedule_id=schedule_id,
        medicine_id=reminder.medicine_id,
        medicine_name=reminder.medicine_name,
        dosage=reminder.dosage,
        action=action,
        action_time=action_time_str,
        scheduled_date=reminder.scheduled_date,
        scheduled_time=reminder.scheduled_time,
        notes=notes,
    )
    db.insert_history(history_entry)
    return reminder


# ------------------------------------------------------------------
# Statistics & Reporting Procedures
# ------------------------------------------------------------------
def calculate_user_statistics(
    db: DatabaseManager,
    user_id: int,
    target_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Combine declarative SQL summaries with functional calculations
    to return today's dashboard stats and 7-day adherence metrics.
    """
    today_str = target_date or date.today().strftime("%Y-%m-%d")
    today_dt = datetime.strptime(today_str, "%Y-%m-%d").date()
    week_start_str = (today_dt - timedelta(days=6)).strftime("%Y-%m-%d")

    dashboard = db.get_dashboard_summary_sql(user_id, today_str)
    weekly_raw = db.get_daily_breakdown_sql(user_id, week_start_str, today_str)
    weekly_series = compute_weekly_adherence_series(weekly_raw)

    weekly_taken = sum(int(d["taken"]) for d in weekly_raw)
    weekly_skipped = sum(int(d["skipped"]) for d in weekly_raw)
    weekly_missed = sum(int(d["missed"]) for d in weekly_raw)
    weekly_pending = sum(int(d["pending"]) for d in weekly_raw)
    weekly_actionable = weekly_taken + weekly_skipped + weekly_missed

    today_actionable = dashboard["taken"] + dashboard["skipped"] + dashboard["missed"]

    return {
        **dashboard,
        "today_date": today_str,
        "today_adherence": calculate_adherence_percentage(dashboard["taken"], today_actionable),
        "weekly_taken": weekly_taken,
        "weekly_skipped": weekly_skipped,
        "weekly_missed": weekly_missed,
        "weekly_pending": weekly_pending,
        "weekly_total": weekly_taken + weekly_skipped + weekly_missed + weekly_pending,
        "weekly_adherence": calculate_adherence_percentage(weekly_taken, weekly_actionable),
        "weekly_series": weekly_series,
    }


def generate_daily_report(
    db: DatabaseManager, user_id: int, target_date: Optional[str] = None
) -> str:
    """Generate a formatted plain-text daily medication adherence report."""
    day_str = target_date or date.today().strftime("%Y-%m-%d")
    stats = calculate_user_statistics(db, user_id, day_str)
    schedules = sort_schedules_chronologically(db.get_schedules_by_user(user_id, target_date=day_str))
    counts = compute_status_counts(schedules)

    lines = [
        f"=== DAILY MEDICATION REPORT ({day_str}) ===",
        f"Total Registered Medicines : {stats['total_medicines']}",
        f"Today's Scheduled Doses    : {counts['total']}",
        f"Taken                      : {counts['taken']}",
        f"Pending / Snoozed          : {counts['pending']}",
        f"Skipped                    : {counts['skipped']}",
        f"Missed                     : {counts['missed']}",
        f"Daily Adherence Rate       : {stats['today_adherence']:.1f}%",
        "",
        "Scheduled Doses:",
    ]
    if not schedules:
        lines.append("  No doses scheduled for this date.")
    else:
        for s in schedules:
            lines.append(f"  - {s.scheduled_time} | {s.medicine_name} ({s.dosage}) -> {s.status}")
    return "\n".join(lines)


def generate_weekly_report(
    db: DatabaseManager, user_id: int, end_date: Optional[str] = None
) -> str:
    """Generate a formatted 7-day weekly medication adherence report."""
    end_str = end_date or date.today().strftime("%Y-%m-%d")
    stats = calculate_user_statistics(db, user_id, end_str)
    end_dt = datetime.strptime(end_str, "%Y-%m-%d").date()
    start_str = (end_dt - timedelta(days=6)).strftime("%Y-%m-%d")

    lines = [
        f"=== WEEKLY MEDICATION REPORT ({start_str} to {end_str}) ===",
        f"Total Doses (7 Days)       : {stats['weekly_total']}",
        f"Taken                      : {stats['weekly_taken']}",
        f"Pending / Snoozed          : {stats['weekly_pending']}",
        f"Skipped                    : {stats['weekly_skipped']}",
        f"Missed                     : {stats['weekly_missed']}",
        f"Weekly Adherence Rate      : {stats['weekly_adherence']:.1f}%",
        "",
        "Day-by-Day Breakdown:",
    ]
    if not stats["weekly_series"]:
        lines.append("  No doses recorded in this 7-day window.")
    else:
        for row in stats["weekly_series"]:
            lines.append(
                f"  - {row['scheduled_date']}: Total={row['total']}, Taken={row['taken']}, "
                f"Skipped={row['skipped']}, Missed={row['missed']}, Pending={row['pending']} "
                f"({row['adherence_pct']:.1f}% adherence)"
            )
    return "\n".join(lines)


def export_history_to_csv(records: List[MedicationHistory], file_path: str) -> int:
    """Export filtered MedicationHistory records to CSV. Returns exported row count."""
    with open(file_path, mode="w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "History ID",
                "Medicine",
                "Dosage",
                "Action",
                "Action Time",
                "Scheduled Date",
                "Scheduled Time",
                "Notes",
            ]
        )
        for rec in records:
            writer.writerow(
                [
                    rec.id,
                    rec.medicine_name,
                    rec.dosage,
                    rec.action,
                    rec.action_time,
                    rec.scheduled_date,
                    rec.scheduled_time,
                    rec.notes,
                ]
            )
    return len(records)
