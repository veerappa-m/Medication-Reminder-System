"""
Integration tests for the Flask Web Presentation Layer (src/web).
"""

from datetime import date
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_take_your_meds"))

from src.web import create_app


class TestWebRoutes(unittest.TestCase):
    """End-to-end tests using Flask test_client against a temporary SQLite DB."""

    def setUp(self) -> None:
        self._tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp_db.close()
        self.app = create_app(db_path=self._tmp_db.name)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.app.config["DB_MANAGER"].close()
        if os.path.exists(self._tmp_db.name):
            os.remove(self._tmp_db.name)

    def _register_and_login(self) -> None:
        res = self.client.post(
            "/login",
            data={
                "form_mode": "register",
                "username": "web_user",
                "full_name": "Web Patient",
                "email": "web@example.com",
                "password": "password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        res = self.client.post(
            "/login",
            data={"form_mode": "login", "username": "web_user", "password": "password123"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Medication Dashboard", res.data)

    def test_web_full_medication_flow(self) -> None:
        # 1. Auth
        self._register_and_login()

        # 2. Create course
        today_str = date.today().strftime("%Y-%m-%d")
        res = self.client.post(
            "/courses",
            data={
                "op": "save",
                "course_name": "Web Recovery",
                "start_date": today_str,
                "duration_days": "3",
                "description": "Test course",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Web Recovery", res.data)

        # 3. Add medicine
        db = self.app.config["DB_MANAGER"]
        user = db.get_user_by_username("web_user")
        course_id = db.get_courses_by_user(user.id)[0].id
        res = self.client.post(
            "/medicines",
            data={
                "op": "save",
                "course_id": str(course_id),
                "medicine_name": "Vitamin C",
                "dosage": "500 mg",
                "frequency": "Once Daily",
                "daily_timings": "23:59",
                "instructions": "After dinner",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Vitamin C", res.data)

        # 4. Dashboard & Test Reminder API
        dash = self.client.get("/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"Vitamin C", dash.data)

        poll = self.client.get("/api/reminders/poll")
        self.assertEqual(poll.status_code, 200)
        self.assertIn("due", poll.get_json())

        test_api = self.client.get("/api/reminders/test")
        self.assertEqual(test_api.status_code, 200)
        self.assertEqual(test_api.get_json()["reminder"]["medicine_name"], "Vitamin C")

        # 5. Record Taken action
        sched = db.get_schedules_by_user(user.id, target_date=today_str)[0]
        res = self.client.post(
            "/reminders/action",
            data={"schedule_id": str(sched.id), "action": "Taken", "next": "/history"},
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Vitamin C", res.data)

        # 6. History CSV & Analytics PNG charts
        csv_res = self.client.get("/history/export")
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn(b"Vitamin C", csv_res.data)

        analytics_res = self.client.get("/analytics")
        self.assertEqual(analytics_res.status_code, 200)
        self.assertIn(b"Reports &amp; Adherence Analytics", analytics_res.data)

        pie_res = self.client.get("/analytics/pie.png")
        self.assertEqual(pie_res.status_code, 200)
        self.assertEqual(pie_res.mimetype, "image/png")

        bar_res = self.client.get("/analytics/bar.png")
        self.assertEqual(bar_res.status_code, 200)
        self.assertEqual(bar_res.mimetype, "image/png")


if __name__ == "__main__":
    unittest.main(verbosity=2)
