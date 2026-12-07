"""
Comprehensive Test Suite (18 Test Cases) for:
Take Your Meds - Smart Medication Reminder and Tracking System
"""

from datetime import date, datetime, timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.bll import (
    ValidationError,
    add_course,
    add_medicine,
    authenticate_user,
    calculate_adherence_percentage,
    calculate_user_statistics,
    delete_course_record,
    delete_medicine_record,
    filter_courses_by_status,
    filter_history_records,
    generate_daily_report,
    generate_weekly_report,
    record_medication_action,
    register_user,
    sort_schedules_chronologically,
    update_course_record,
    update_medicine_record,
)
from src.dal import DatabaseManager, DuplicateRecordError
from src.models import BaseEntity, Person, User, format_entity_summary
from src.services import ReminderService


class TestTakeYourMeds(unittest.TestCase):
    """Covers OOP, DAL, BLL, Functional, Reminder Service, and Validation requirements."""

    def setUp(self) -> None:
        self.db = DatabaseManager(db_path=":memory:")
        self.service = ReminderService(self.db, missed_grace_minutes=30)

    def tearDown(self) -> None:
        self.db.close()

    def test_tc01_user_registration_success(self) -> None:
        user = register_user(self.db, "ananya_s", "Ananya Sharma", "pass1234", "ananya@example.com")
        self.assertIsNotNone(user.id)
        self.assertEqual(user.username, "ananya_s")
        self.assertNotEqual(user.password_hash, "pass1234")
        self.assertIsInstance(user, Person)
        self.assertIsInstance(user, BaseEntity)

    def test_tc02_duplicate_user_registration_blocked(self) -> None:
        register_user(self.db, "rahul01", "Rahul Verma", "secret99")
        with self.assertRaises(DuplicateRecordError):
            register_user(self.db, "rahul01", "Rahul Duplicate", "secret99")

    def test_tc03_login_validation_valid_and_invalid(self) -> None:
        register_user(self.db, "meera_k", "Meera Krishnan", "medpass1")
        logged_in = authenticate_user(self.db, "meera_k", "medpass1")
        self.assertEqual(logged_in.full_name, "Meera Krishnan")
        with self.assertRaises(ValidationError):
            authenticate_user(self.db, "meera_k", "wrong_pass")

    def test_tc04_empty_field_and_invalid_date_validation(self) -> None:
        user = register_user(self.db, "user1", "User One", "pass1234")
        with self.assertRaises(ValidationError):
            add_course(self.db, user.id, "", "2026-12-06", 5)  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            add_course(self.db, user.id, "Fever Course", "06-12-2026", 5)  # type: ignore[arg-type]

    def test_tc05_create_and_display_active_completed_courses(self) -> None:
        user = register_user(self.db, "user2", "User Two", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        past_str = (date.today() - timedelta(days=20)).strftime("%Y-%m-%d")

        c_active = add_course(self.db, user.id, "Recovery Course", today_str, 7, "Post-op")  # type: ignore[arg-type]
        c_done = add_course(self.db, user.id, "Past Course", past_str, 5)  # type: ignore[arg-type]

        self.assertEqual(c_active.status, "Active")
        self.assertEqual(c_done.status, "Completed")
        courses = self.db.get_courses_by_user(user.id)  # type: ignore[arg-type]
        self.assertEqual(len(filter_courses_by_status(courses, "Active")), 1)
        self.assertEqual(len(filter_courses_by_status(courses, "Completed")), 1)

    def test_tc06_edit_and_delete_course(self) -> None:
        user = register_user(self.db, "user3", "User Three", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Vitamin Plan", today_str, 5)  # type: ignore[arg-type]

        updated = update_course_record(
            self.db, user.id, course.id, "Vitamin D Plan", today_str, 10, "Updated"  # type: ignore[arg-type]
        )
        self.assertEqual(updated.course_name, "Vitamin D Plan")
        self.assertEqual(updated.duration_days, 10)

        delete_course_record(self.db, user.id, course.id)  # type: ignore[arg-type]
        self.assertIsNone(self.db.get_course_by_id(course.id))  # type: ignore[arg-type]

    def test_tc07_invalid_dosage_and_timing_validation(self) -> None:
        user = register_user(self.db, "user4", "User Four", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Daily Care", today_str, 3)  # type: ignore[arg-type]

        with self.assertRaises(ValidationError):
            add_medicine(self.db, user.id, course.id, "Paracetamol", "abc", "Once", "08:00")  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            add_medicine(self.db, user.id, course.id, "Paracetamol", "500 mg", "Once", "25:99")  # type: ignore[arg-type]

    def test_tc08_add_medicine_and_generate_schedules(self) -> None:
        user = register_user(self.db, "user5", "User Five", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Antibiotics", today_str, 3)  # type: ignore[arg-type]

        med = add_medicine(
            self.db,
            user.id,  # type: ignore[arg-type]
            course.id,  # type: ignore[arg-type]
            "Amoxicillin",
            "500 mg",
            "Twice Daily",
            "08:00, 20:00",
            "After food",
        )
        self.assertIsNotNone(med.id)
        schedules = self.db.get_schedules_by_user(user.id)  # type: ignore[arg-type]
        # 3 days * 2 timings = 6 schedules
        self.assertEqual(len(schedules), 6)

    def test_tc09_edit_and_delete_medicine(self) -> None:
        user = register_user(self.db, "user6", "User Six", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Pain Relief", today_str, 2)  # type: ignore[arg-type]
        med = add_medicine(self.db, user.id, course.id, "Ibuprofen", "200 mg", "Once", "09:00")  # type: ignore[arg-type]

        update_medicine_record(
            self.db, user.id, med.id, "Ibuprofen", "400 mg", "Twice Daily", "09:00, 21:00"  # type: ignore[arg-type]
        )
        schedules = self.db.get_schedules_by_user(user.id)  # type: ignore[arg-type]
        self.assertEqual(len(schedules), 4)  # 2 days * 2 timings

        delete_medicine_record(self.db, user.id, med.id)  # type: ignore[arg-type]
        self.assertEqual(len(self.db.get_schedules_by_user(user.id)), 0)  # type: ignore[arg-type]

    def test_tc10_duplicate_medicine_in_same_course_blocked(self) -> None:
        user = register_user(self.db, "user7", "User Seven", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Cardio", today_str, 5)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Aspirin", "75 mg", "Once", "08:00")  # type: ignore[arg-type]
        with self.assertRaises(DuplicateRecordError):
            add_medicine(self.db, user.id, course.id, "Aspirin", "75 mg", "Once", "08:00")  # type: ignore[arg-type]

    def test_tc11_smart_reminder_due_detection(self) -> None:
        user = register_user(self.db, "user8", "User Eight", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Morning Care", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Metformin", "500 mg", "Once", "08:00")  # type: ignore[arg-type]

        check_dt = datetime.strptime(f"{today_str} 08:05", "%Y-%m-%d %H:%M")
        res = self.service.evaluate_user_reminders(user.id, now=check_dt)  # type: ignore[arg-type]
        self.assertEqual(len(res["due"]), 1)
        self.assertEqual(res["due"][0].medicine_name, "Metformin")

    def test_tc12_snooze_10_minutes_and_retrigger(self) -> None:
        user = register_user(self.db, "user9", "User Nine", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Snooze Plan", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Cetirizine", "10 mg", "Once", "09:00")  # type: ignore[arg-type]
        sched = self.db.get_schedules_by_user(user.id, target_date=today_str)[0]  # type: ignore[arg-type]

        snooze_now = datetime.strptime(f"{today_str} 09:02:00", "%Y-%m-%d %H:%M:%S")
        updated = record_medication_action(
            self.db, user.id, sched.id, "Snoozed", snooze_minutes=10, now=snooze_now  # type: ignore[arg-type]
        )
        self.assertEqual(updated.status, "Snoozed")
        self.assertEqual(updated.snooze_until, f"{today_str} 09:12:00")

        before_elapsed = datetime.strptime(f"{today_str} 09:08:00", "%Y-%m-%d %H:%M:%S")
        self.assertEqual(len(self.service.evaluate_user_reminders(user.id, now=before_elapsed)["due"]), 0)  # type: ignore[arg-type]

        after_elapsed = datetime.strptime(f"{today_str} 09:12:30", "%Y-%m-%d %H:%M:%S")
        due_after = self.service.evaluate_user_reminders(user.id, now=after_elapsed)["due"]  # type: ignore[arg-type]
        self.assertEqual(len(due_after), 1)

    def test_tc13_missed_dose_detection(self) -> None:
        user = register_user(self.db, "user10", "User Ten", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Missed Test", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Atorvastatin", "20 mg", "Once", "07:00")  # type: ignore[arg-type]

        late_dt = datetime.strptime(f"{today_str} 08:00", "%Y-%m-%d %H:%M")
        res = self.service.evaluate_user_reminders(user.id, now=late_dt)  # type: ignore[arg-type]
        self.assertEqual(len(res["newly_missed"]), 1)
        self.assertEqual(res["newly_missed"][0].status, "Missed")

    def test_tc14_prevent_duplicate_medication_action(self) -> None:
        user = register_user(self.db, "user11", "User Eleven", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Dup Action", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Zinc", "50 mg", "Once", "10:00")  # type: ignore[arg-type]
        sched = self.db.get_schedules_by_user(user.id, target_date=today_str)[0]  # type: ignore[arg-type]

        record_medication_action(self.db, user.id, sched.id, "Taken")  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            record_medication_action(self.db, user.id, sched.id, "Skipped")  # type: ignore[arg-type]

    def test_tc15_history_search_and_filter_functional(self) -> None:
        user = register_user(self.db, "user12", "User Twelve", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Combo", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Dolo 650", "650 mg", "Once", "08:00")  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "B-Complex", "1 tablet", "Once", "09:00")  # type: ignore[arg-type]

        scheds = sort_schedules_chronologically(self.db.get_schedules_by_user(user.id, target_date=today_str))  # type: ignore[arg-type]
        record_medication_action(self.db, user.id, scheds[0].id, "Taken")  # type: ignore[arg-type]
        record_medication_action(self.db, user.id, scheds[1].id, "Skipped")  # type: ignore[arg-type]

        history = self.db.get_history_by_user(user.id)  # type: ignore[arg-type]
        by_name = filter_history_records(history, search_text="dolo")
        self.assertEqual(len(by_name), 1)
        self.assertEqual(by_name[0].medicine_name, "Dolo 650")

        by_status = filter_history_records(history, status="Skipped", target_date=today_str)
        self.assertEqual(len(by_status), 1)
        self.assertEqual(by_status[0].medicine_name, "B-Complex")

    def test_tc16_dashboard_stats_and_adherence_reports(self) -> None:
        user = register_user(self.db, "user13", "User Thirteen", "pass1234")
        today_str = date.today().strftime("%Y-%m-%d")
        course = add_course(self.db, user.id, "Analytics Plan", today_str, 1)  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Med A", "10 mg", "Twice", "08:00, 12:00")  # type: ignore[arg-type]
        add_medicine(self.db, user.id, course.id, "Med B", "20 mg", "Once", "16:00")  # type: ignore[arg-type]

        scheds = sort_schedules_chronologically(self.db.get_schedules_by_user(user.id, target_date=today_str))  # type: ignore[arg-type]
        record_medication_action(self.db, user.id, scheds[0].id, "Taken")  # type: ignore[arg-type]
        record_medication_action(self.db, user.id, scheds[1].id, "Skipped")  # type: ignore[arg-type]

        stats = calculate_user_statistics(self.db, user.id, today_str)  # type: ignore[arg-type]
        self.assertEqual(stats["total_medicines"], 2)
        self.assertEqual(stats["today_scheduled"], 3)
        self.assertEqual(stats["taken"], 1)
        self.assertEqual(stats["skipped"], 1)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(calculate_adherence_percentage(1, 2), 50.0)

        daily_rpt = generate_daily_report(self.db, user.id, today_str)  # type: ignore[arg-type]
        weekly_rpt = generate_weekly_report(self.db, user.id, today_str)  # type: ignore[arg-type]
        self.assertIn("DAILY MEDICATION REPORT", daily_rpt)
        self.assertIn("WEEKLY MEDICATION REPORT", weekly_rpt)

    def test_tc17_polymorphism_and_test_reminder_builder(self) -> None:
        user = register_user(self.db, "user14", "User Fourteen", "pass1234")
        self.assertIn("User(@user14", format_entity_summary(user))
        test_rem = self.service.build_test_reminder(user.id)  # type: ignore[arg-type]
        self.assertIn("Reminder:", format_entity_summary(test_rem))
        self.assertEqual(test_rem.medicine_name, "Sample Vitamin D3")


if __name__ == "__main__":
    unittest.main(verbosity=2)
