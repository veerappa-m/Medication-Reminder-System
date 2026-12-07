"""
Functional Programming utilities.
Demonstrates pure functions, lambda expressions, map(), filter(), sorted(),
and list comprehensions for filtering records, sorting schedules, and computing statistics.
"""

from typing import Any, Callable, Dict, Iterable, List, Optional

from src.models import MedicationCourse, MedicationHistory, Reminder


def calculate_adherence_percentage(taken_count: int, total_actionable: int) -> float:
    """
    Pure function to calculate medication adherence percentage.
    Uses taken / (taken + skipped + missed) or total scheduled doses.
    """
    if total_actionable <= 0:
        return 0.0
    return round((taken_count / total_actionable) * 100.0, 2)


def sort_schedules_chronologically(schedules: Iterable[Reminder]) -> List[Reminder]:
    """
    Pure function using sorted() and a lambda key to order schedules
    by scheduled_date, scheduled_time, and medicine_name.
    """
    return sorted(
        schedules,
        key=lambda r: (r.scheduled_date, r.scheduled_time, r.medicine_name.lower()),
    )


def filter_reminders_by_status(
    reminders: Iterable[Reminder], allowed_statuses: Iterable[str]
) -> List[Reminder]:
    """Pure function using filter() and lambda to retain matching reminder statuses."""
    allowed_set = set(allowed_statuses)
    return list(filter(lambda r: r.status in allowed_set, reminders))


def filter_history_records(
    records: Iterable[MedicationHistory],
    search_text: str = "",
    status: str = "All",
    target_date: Optional[str] = None,
) -> List[MedicationHistory]:
    """
    Pure function using filter() and lambda expressions to filter history records
    by medicine name substring, action status, and scheduled date.
    """
    query = search_text.strip().lower()
    predicate: Callable[[MedicationHistory], bool] = lambda rec: (
        (not query or query in rec.medicine_name.lower())
        and (status == "All" or rec.action == status)
        and (not target_date or rec.scheduled_date == target_date)
    )
    return list(filter(predicate, records))


def filter_courses_by_status(
    courses: Iterable[MedicationCourse], status_filter: str = "All"
) -> List[MedicationCourse]:
    """Pure function filtering Active vs Completed courses."""
    if status_filter == "All":
        return list(courses)
    return list(filter(lambda c: c.status == status_filter, courses))


def format_schedule_labels(reminders: Iterable[Reminder]) -> List[str]:
    """Pure function using map() and lambda to transform Reminder objects into display strings."""
    return list(
        map(
            lambda r: f"{r.scheduled_date} {r.scheduled_time} | {r.medicine_name} ({r.dosage}) - {r.status}",
            reminders,
        )
    )


def extract_unique_medicine_names(records: Iterable[Reminder | MedicationHistory]) -> List[str]:
    """Pure function using list comprehension and sorted() to extract unique medicine names."""
    return sorted({rec.medicine_name for rec in records})


def compute_status_counts(reminders: Iterable[Reminder]) -> Dict[str, int]:
    """
    Pure function using list comprehensions and filter() to summarize counts by status.
    """
    items = list(reminders)
    pending_list = [r for r in items if r.status in ("Pending", "Snoozed")]
    taken_list = [r for r in items if r.status == "Taken"]
    skipped_list = [r for r in items if r.status == "Skipped"]
    missed_list = [r for r in items if r.status == "Missed"]
    return {
        "total": len(items),
        "taken": len(taken_list),
        "pending": len(pending_list),
        "skipped": len(skipped_list),
        "missed": len(missed_list),
    }


def compute_weekly_adherence_series(
    daily_rows: Iterable[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Pure function using map() and lambda to enrich daily SQL breakdown rows
    with computed adherence percentage.
    """
    return list(
        map(
            lambda row: {
                **row,
                "adherence_pct": calculate_adherence_percentage(
                    int(row.get("taken", 0)),
                    int(row.get("taken", 0))
                    + int(row.get("skipped", 0))
                    + int(row.get("missed", 0)),
                ),
            },
            daily_rows,
        )
    )
