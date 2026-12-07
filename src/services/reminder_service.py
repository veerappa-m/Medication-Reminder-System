"""
Reminder Service Layer.
Periodically evaluates scheduled doses against the current datetime,
marks overdue doses as Missed, surfaces due reminders (including elapsed Snooze timers),
and supports an on-demand test reminder trigger.
"""

from datetime import datetime
from typing import Dict, List, Optional, Set

from src.bll.procedures import record_medication_action
from src.dal.database_manager import DatabaseManager
from src.models import Reminder


class ReminderService:
    """Service responsible for checking due reminders and missed doses."""

    def __init__(self, db: DatabaseManager, missed_grace_minutes: int = 30) -> None:
        self._db = db
        self._missed_grace_minutes = missed_grace_minutes
        # Track schedule IDs already popped up in this session so we don't spam repeatedly
        self._notified_keys: Set[str] = set()

    @property
    def missed_grace_minutes(self) -> int:
        return self._missed_grace_minutes

    def reset_session_notifications(self) -> None:
        self._notified_keys.clear()

    def clear_notification_for_schedule(self, schedule_id: int) -> None:
        keys_to_drop = [k for k in self._notified_keys if k.startswith(f"{schedule_id}:")]
        for k in keys_to_drop:
            self._notified_keys.discard(k)

    def evaluate_user_reminders(
        self,
        user_id: int,
        now: Optional[datetime] = None,
    ) -> Dict[str, List[Reminder]]:
        """
        Check all Pending/Snoozed schedules up to today for the user:
        1. Mark overdue doses past the grace window as Missed (and log to history).
        2. Collect due reminders that haven't been popped up yet for their current state.
        Returns {'due': [...], 'newly_missed': [...]}.
        """
        current = now or datetime.now()
        today_str = current.strftime("%Y-%m-%d")
        all_schedules = self._db.get_schedules_by_user(user_id)

        due_reminders: List[Reminder] = []
        newly_missed: List[Reminder] = []

        for rem in all_schedules:
            if rem.status not in ("Pending", "Snoozed"):
                continue

            # Past dates or past today's grace window -> Missed
            if rem.scheduled_date <= today_str and rem.is_overdue_missed(
                now=current, missed_grace_minutes=self._missed_grace_minutes
            ):
                if rem.id is not None:
                    updated = record_medication_action(
                        self._db,
                        user_id=user_id,
                        schedule_id=rem.id,
                        action="Missed",
                        notes="Automatically marked as Missed after grace window elapsed.",
                        now=current,
                    )
                    newly_missed.append(updated)
                continue

            # Check if due right now
            if rem.scheduled_date == today_str and rem.is_due(
                now=current, missed_grace_minutes=self._missed_grace_minutes
            ):
                notif_key = f"{rem.id}:{rem.status}:{rem.snooze_until or ''}"
                if notif_key not in self._notified_keys:
                    self._notified_keys.add(notif_key)
                    due_reminders.append(rem)

        return {"due": due_reminders, "newly_missed": newly_missed}

    def build_test_reminder(self, user_id: int) -> Reminder:
        """
        Return the next pending/snoozed reminder for testing, or build a realistic
        demo Reminder object if the user has no pending schedules yet.
        """
        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        schedules = self._db.get_schedules_by_user(user_id, target_date=today_str)
        for rem in schedules:
            if rem.status in ("Pending", "Snoozed"):
                return rem

        # Fallback virtual test reminder (id=None signals demo-only test popup)
        return Reminder(
            entity_id=None,
            medicine_id=0,
            user_id=user_id,
            medicine_name="Sample Vitamin D3",
            dosage="1000 IU",
            scheduled_date=today_str,
            scheduled_time=now.strftime("%H:%M"),
            status="Pending",
            instructions="Test reminder preview (add a medicine to test live DB persistence).",
            course_name="Demo Course",
        )
