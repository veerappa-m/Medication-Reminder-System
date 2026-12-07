"""
Data Access Layer (DAL): SQLite DatabaseManager.
Demonstrates Declarative Programming (SQL queries, JOINs, aggregations, filters)
and OOP encapsulation of database persistence.
"""

from contextlib import contextmanager
from datetime import datetime
import os
import sqlite3
import threading
from typing import Any, Dict, Iterator, List, Optional

from src.models import (
    MedicationCourse,
    MedicationHistory,
    Medicine,
    Reminder,
    User,
)


class DatabaseError(Exception):
    """Raised when a database operation fails."""


class DuplicateRecordError(DatabaseError):
    """Raised when attempting to insert a duplicate unique record."""


class DatabaseManager:
    """Manages SQLite connections, schema initialization, and declarative SQL operations."""

    def __init__(self, db_path: str = "data/take_your_meds.db") -> None:
        self._db_path = db_path
        if db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(db_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self.initialize_schema()

    @property
    def db_path(self) -> str:
        return self._db_path

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Cursor]:
        with self._lock:
            cursor = self._conn.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys = ON;")
                yield cursor
                self._conn.commit()
            except sqlite3.IntegrityError as exc:
                self._conn.rollback()
                msg = str(exc)
                if "UNIQUE constraint failed" in msg:
                    raise DuplicateRecordError("A matching record already exists.") from exc
                raise DatabaseError(f"Database integrity error: {msg}") from exc
            except sqlite3.Error as exc:
                self._conn.rollback()
                raise DatabaseError(f"Database error: {exc}") from exc

    def close(self) -> None:
        with self._lock:
            if self._conn:
                self._conn.close()

    def initialize_schema(self) -> None:
        """Create normalized relational tables with primary keys and foreign keys."""
        schema_sql = """
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS Users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            email TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS MedicationCourses (
            course_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            course_name TEXT NOT NULL,
            start_date TEXT NOT NULL,
            duration_days INTEGER NOT NULL CHECK (duration_days > 0),
            description TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
            UNIQUE (user_id, course_name, start_date)
        );

        CREATE TABLE IF NOT EXISTS Medicines (
            medicine_id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER NOT NULL,
            medicine_name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            frequency TEXT NOT NULL,
            daily_timings TEXT NOT NULL,
            instructions TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (course_id) REFERENCES MedicationCourses(course_id) ON DELETE CASCADE,
            UNIQUE (course_id, medicine_name)
        );

        CREATE TABLE IF NOT EXISTS MedicationSchedules (
            schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            scheduled_date TEXT NOT NULL,
            scheduled_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
                CHECK (status IN ('Pending', 'Taken', 'Skipped', 'Missed', 'Snoozed')),
            snooze_until TEXT DEFAULT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (medicine_id) REFERENCES Medicines(medicine_id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
            UNIQUE (medicine_id, scheduled_date, scheduled_time)
        );

        CREATE TABLE IF NOT EXISTS MedicationHistory (
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            schedule_id INTEGER NOT NULL,
            medicine_id INTEGER NOT NULL,
            medicine_name TEXT NOT NULL,
            dosage TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('Taken', 'Skipped', 'Missed', 'Snoozed')),
            action_time TEXT NOT NULL,
            scheduled_date TEXT NOT NULL,
            scheduled_time TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (schedule_id) REFERENCES MedicationSchedules(schedule_id) ON DELETE CASCADE,
            FOREIGN KEY (medicine_id) REFERENCES Medicines(medicine_id) ON DELETE CASCADE
        );
        """
        with self._lock:
            try:
                self._conn.executescript(schema_sql)
                self._conn.commit()
            except sqlite3.Error as exc:
                raise DatabaseError(f"Failed to initialize schema: {exc}") from exc

    # ------------------------------------------------------------------
    # Users
    # ------------------------------------------------------------------
    def create_user(self, user: User) -> User:
        user.validate()
        sql = """
        INSERT INTO Users (username, full_name, email, password_hash, salt, created_at)
        VALUES (?, ?, ?, ?, ?, ?);
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    user.username.lower(),
                    user.full_name,
                    user.email,
                    user.password_hash,
                    user.salt,
                    user.created_at,
                ),
            )
            user.id = cur.lastrowid
        return user

    def get_user_by_username(self, username: str) -> Optional[User]:
        sql = """
        SELECT user_id, username, full_name, email, password_hash, salt, created_at
        FROM Users
        WHERE LOWER(username) = LOWER(?);
        """
        with self._lock:
            row = self._conn.execute(sql, (username.strip(),)).fetchone()
        if not row:
            return None
        return User(
            entity_id=row["user_id"],
            username=row["username"],
            full_name=row["full_name"],
            email=row["email"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            created_at=row["created_at"],
        )

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        sql = """
        SELECT user_id, username, full_name, email, password_hash, salt, created_at
        FROM Users
        WHERE user_id = ?;
        """
        with self._lock:
            row = self._conn.execute(sql, (user_id,)).fetchone()
        if not row:
            return None
        return User(
            entity_id=row["user_id"],
            username=row["username"],
            full_name=row["full_name"],
            email=row["email"],
            password_hash=row["password_hash"],
            salt=row["salt"],
            created_at=row["created_at"],
        )

    # ------------------------------------------------------------------
    # MedicationCourses
    # ------------------------------------------------------------------
    def create_course(self, course: MedicationCourse) -> MedicationCourse:
        course.validate()
        sql = """
        INSERT INTO MedicationCourses
            (user_id, course_name, start_date, duration_days, description, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    course.user_id,
                    course.course_name,
                    course.start_date,
                    course.duration_days,
                    course.description,
                    course.status,
                    course.created_at,
                ),
            )
            course.id = cur.lastrowid
        return course

    def get_courses_by_user(self, user_id: int) -> List[MedicationCourse]:
        sql = """
        SELECT course_id, user_id, course_name, start_date, duration_days, description, status, created_at
        FROM MedicationCourses
        WHERE user_id = ?
        ORDER BY start_date DESC, course_id DESC;
        """
        with self._lock:
            rows = self._conn.execute(sql, (user_id,)).fetchall()
        return [
            MedicationCourse(
                entity_id=r["course_id"],
                user_id=r["user_id"],
                course_name=r["course_name"],
                start_date=r["start_date"],
                duration_days=r["duration_days"],
                description=r["description"],
                status=r["status"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_course_by_id(self, course_id: int) -> Optional[MedicationCourse]:
        sql = """
        SELECT course_id, user_id, course_name, start_date, duration_days, description, status, created_at
        FROM MedicationCourses
        WHERE course_id = ?;
        """
        with self._lock:
            r = self._conn.execute(sql, (course_id,)).fetchone()
        if not r:
            return None
        return MedicationCourse(
            entity_id=r["course_id"],
            user_id=r["user_id"],
            course_name=r["course_name"],
            start_date=r["start_date"],
            duration_days=r["duration_days"],
            description=r["description"],
            status=r["status"],
            created_at=r["created_at"],
        )

    def update_course(self, course: MedicationCourse) -> None:
        if course.id is None:
            raise DatabaseError("Cannot update course without an ID.")
        course.validate()
        sql = """
        UPDATE MedicationCourses
        SET course_name = ?, start_date = ?, duration_days = ?, description = ?, status = ?
        WHERE course_id = ? AND user_id = ?;
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    course.course_name,
                    course.start_date,
                    course.duration_days,
                    course.description,
                    course.status,
                    course.id,
                    course.user_id,
                ),
            )

    def delete_course(self, course_id: int, user_id: int) -> None:
        sql = "DELETE FROM MedicationCourses WHERE course_id = ? AND user_id = ?;"
        with self._transaction() as cur:
            cur.execute(sql, (course_id, user_id))

    # ------------------------------------------------------------------
    # Medicines
    # ------------------------------------------------------------------
    def create_medicine(self, medicine: Medicine) -> Medicine:
        medicine.validate()
        sql = """
        INSERT INTO Medicines
            (course_id, medicine_name, dosage, frequency, daily_timings, instructions, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    medicine.course_id,
                    medicine.medicine_name,
                    medicine.dosage,
                    medicine.frequency,
                    medicine.daily_timings_str,
                    medicine.instructions,
                    medicine.created_at,
                ),
            )
            medicine.id = cur.lastrowid
        return medicine

    def get_medicines_by_course(self, course_id: int) -> List[Medicine]:
        sql = """
        SELECT medicine_id, course_id, medicine_name, dosage, frequency, daily_timings, instructions, created_at
        FROM Medicines
        WHERE course_id = ?
        ORDER BY medicine_name ASC;
        """
        with self._lock:
            rows = self._conn.execute(sql, (course_id,)).fetchall()
        return [
            Medicine(
                entity_id=r["medicine_id"],
                course_id=r["course_id"],
                medicine_name=r["medicine_name"],
                dosage=r["dosage"],
                frequency=r["frequency"],
                daily_timings=r["daily_timings"],
                instructions=r["instructions"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    def get_medicines_by_user(self, user_id: int) -> List[Dict[str, Any]]:
        """Declarative JOIN returning all medicines with parent course details for a user."""
        sql = """
        SELECT
            m.medicine_id, m.course_id, m.medicine_name, m.dosage,
            m.frequency, m.daily_timings, m.instructions, m.created_at,
            c.course_name, c.start_date, c.duration_days, c.status AS course_status
        FROM Medicines m
        INNER JOIN MedicationCourses c ON m.course_id = c.course_id
        WHERE c.user_id = ?
        ORDER BY c.course_name ASC, m.medicine_name ASC;
        """
        with self._lock:
            rows = self._conn.execute(sql, (user_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_medicine_by_id(self, medicine_id: int) -> Optional[Medicine]:
        sql = """
        SELECT medicine_id, course_id, medicine_name, dosage, frequency, daily_timings, instructions, created_at
        FROM Medicines
        WHERE medicine_id = ?;
        """
        with self._lock:
            r = self._conn.execute(sql, (medicine_id,)).fetchone()
        if not r:
            return None
        return Medicine(
            entity_id=r["medicine_id"],
            course_id=r["course_id"],
            medicine_name=r["medicine_name"],
            dosage=r["dosage"],
            frequency=r["frequency"],
            daily_timings=r["daily_timings"],
            instructions=r["instructions"],
            created_at=r["created_at"],
        )

    def update_medicine(self, medicine: Medicine) -> None:
        if medicine.id is None:
            raise DatabaseError("Cannot update medicine without an ID.")
        medicine.validate()
        sql = """
        UPDATE Medicines
        SET medicine_name = ?, dosage = ?, frequency = ?, daily_timings = ?, instructions = ?
        WHERE medicine_id = ?;
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    medicine.medicine_name,
                    medicine.dosage,
                    medicine.frequency,
                    medicine.daily_timings_str,
                    medicine.instructions,
                    medicine.id,
                ),
            )

    def delete_medicine(self, medicine_id: int) -> None:
        sql = "DELETE FROM Medicines WHERE medicine_id = ?;"
        with self._transaction() as cur:
            cur.execute(sql, (medicine_id,))

    # ------------------------------------------------------------------
    # MedicationSchedules / Reminders
    # ------------------------------------------------------------------
    def insert_schedule_if_missing(
        self,
        medicine_id: int,
        user_id: int,
        scheduled_date: str,
        scheduled_time: str,
        status: str = "Pending",
    ) -> Optional[int]:
        sql = """
        INSERT OR IGNORE INTO MedicationSchedules
            (medicine_id, user_id, scheduled_date, scheduled_time, status, snooze_until, updated_at)
        VALUES (?, ?, ?, ?, ?, NULL, ?);
        """
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._transaction() as cur:
            cur.execute(sql, (medicine_id, user_id, scheduled_date, scheduled_time, status, now_str))
            return cur.lastrowid if cur.rowcount > 0 else None

    def clear_future_pending_schedules(self, medicine_id: int, from_date: str) -> None:
        """Remove un-acted Pending/Snoozed schedules from from_date onward before regenerating."""
        sql = """
        DELETE FROM MedicationSchedules
        WHERE medicine_id = ? AND scheduled_date >= ? AND status IN ('Pending', 'Snoozed');
        """
        with self._transaction() as cur:
            cur.execute(sql, (medicine_id, from_date))

    def get_schedules_by_user(
        self,
        user_id: int,
        target_date: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Reminder]:
        sql = """
        SELECT
            s.schedule_id, s.medicine_id, s.user_id, s.scheduled_date, s.scheduled_time,
            s.status, s.snooze_until, s.updated_at,
            m.medicine_name, m.dosage, m.instructions,
            c.course_name
        FROM MedicationSchedules s
        INNER JOIN Medicines m ON s.medicine_id = m.medicine_id
        INNER JOIN MedicationCourses c ON m.course_id = c.course_id
        WHERE s.user_id = ?
        """
        params: List[Any] = [user_id]
        if target_date:
            sql += " AND s.scheduled_date = ?"
            params.append(target_date)
        if status and status != "All":
            sql += " AND s.status = ?"
            params.append(status)
        sql += " ORDER BY s.scheduled_date ASC, s.scheduled_time ASC;"

        with self._lock:
            rows = self._conn.execute(sql, tuple(params)).fetchall()

        return [
            Reminder(
                entity_id=r["schedule_id"],
                medicine_id=r["medicine_id"],
                user_id=r["user_id"],
                medicine_name=r["medicine_name"],
                dosage=r["dosage"],
                scheduled_date=r["scheduled_date"],
                scheduled_time=r["scheduled_time"],
                status=r["status"],
                snooze_until=r["snooze_until"],
                instructions=r["instructions"],
                course_name=r["course_name"],
                created_at=r["updated_at"],
            )
            for r in rows
        ]

    def get_schedule_by_id(self, schedule_id: int) -> Optional[Reminder]:
        sql = """
        SELECT
            s.schedule_id, s.medicine_id, s.user_id, s.scheduled_date, s.scheduled_time,
            s.status, s.snooze_until, s.updated_at,
            m.medicine_name, m.dosage, m.instructions,
            c.course_name
        FROM MedicationSchedules s
        INNER JOIN Medicines m ON s.medicine_id = m.medicine_id
        INNER JOIN MedicationCourses c ON m.course_id = c.course_id
        WHERE s.schedule_id = ?;
        """
        with self._lock:
            r = self._conn.execute(sql, (schedule_id,)).fetchone()
        if not r:
            return None
        return Reminder(
            entity_id=r["schedule_id"],
            medicine_id=r["medicine_id"],
            user_id=r["user_id"],
            medicine_name=r["medicine_name"],
            dosage=r["dosage"],
            scheduled_date=r["scheduled_date"],
            scheduled_time=r["scheduled_time"],
            status=r["status"],
            snooze_until=r["snooze_until"],
            instructions=r["instructions"],
            course_name=r["course_name"],
            created_at=r["updated_at"],
        )

    def update_schedule_status(
        self,
        schedule_id: int,
        status: str,
        snooze_until: Optional[str] = None,
    ) -> None:
        sql = """
        UPDATE MedicationSchedules
        SET status = ?, snooze_until = ?, updated_at = ?
        WHERE schedule_id = ?;
        """
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._transaction() as cur:
            cur.execute(sql, (status, snooze_until, now_str, schedule_id))

    # ------------------------------------------------------------------
    # MedicationHistory
    # ------------------------------------------------------------------
    def insert_history(self, entry: MedicationHistory) -> MedicationHistory:
        entry.validate()
        sql = """
        INSERT INTO MedicationHistory
            (user_id, schedule_id, medicine_id, medicine_name, dosage,
             action, action_time, scheduled_date, scheduled_time, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        with self._transaction() as cur:
            cur.execute(
                sql,
                (
                    entry.user_id,
                    entry.schedule_id,
                    entry.medicine_id,
                    entry.medicine_name,
                    entry.dosage,
                    entry.action,
                    entry.action_time,
                    entry.scheduled_date,
                    entry.scheduled_time,
                    entry.notes,
                    entry.created_at,
                ),
            )
            entry.id = cur.lastrowid
        return entry

    def get_history_by_user(
        self,
        user_id: int,
        search_query: str = "",
        status_filter: str = "All",
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> List[MedicationHistory]:
        sql = """
        SELECT
            history_id, user_id, schedule_id, medicine_id, medicine_name, dosage,
            action, action_time, scheduled_date, scheduled_time, notes, created_at
        FROM MedicationHistory
        WHERE user_id = ?
        """
        params: List[Any] = [user_id]
        if search_query.strip():
            sql += " AND LOWER(medicine_name) LIKE ?"
            params.append(f"%{search_query.strip().lower()}%")
        if status_filter and status_filter != "All":
            sql += " AND action = ?"
            params.append(status_filter)
        if start_date:
            sql += " AND scheduled_date >= ?"
            params.append(start_date)
        if end_date:
            sql += " AND scheduled_date <= ?"
            params.append(end_date)
        sql += " ORDER BY action_time DESC, history_id DESC;"

        with self._lock:
            rows = self._conn.execute(sql, tuple(params)).fetchall()

        return [
            MedicationHistory(
                entity_id=r["history_id"],
                user_id=r["user_id"],
                schedule_id=r["schedule_id"],
                medicine_id=r["medicine_id"],
                medicine_name=r["medicine_name"],
                dosage=r["dosage"],
                action=r["action"],
                action_time=r["action_time"],
                scheduled_date=r["scheduled_date"],
                scheduled_time=r["scheduled_time"],
                notes=r["notes"],
                created_at=r["created_at"],
            )
            for r in rows
        ]

    # ------------------------------------------------------------------
    # Declarative Summary & Analytics Queries
    # ------------------------------------------------------------------
    def get_dashboard_summary_sql(self, user_id: int, target_date: str) -> Dict[str, int]:
        """
        Declarative SQL aggregation for dashboard metrics on target_date.
        """
        med_count_sql = """
        SELECT COUNT(m.medicine_id) AS total_medicines
        FROM Medicines m
        INNER JOIN MedicationCourses c ON m.course_id = c.course_id
        WHERE c.user_id = ?;
        """
        dose_sql = """
        SELECT
            COUNT(*) AS total_scheduled,
            COALESCE(SUM(CASE WHEN status = 'Taken' THEN 1 ELSE 0 END), 0) AS taken,
            COALESCE(SUM(CASE WHEN status IN ('Pending', 'Snoozed') THEN 1 ELSE 0 END), 0) AS pending,
            COALESCE(SUM(CASE WHEN status = 'Skipped' THEN 1 ELSE 0 END), 0) AS skipped,
            COALESCE(SUM(CASE WHEN status = 'Missed' THEN 1 ELSE 0 END), 0) AS missed
        FROM MedicationSchedules
        WHERE user_id = ? AND scheduled_date = ?;
        """
        with self._lock:
            med_row = self._conn.execute(med_count_sql, (user_id,)).fetchone()
            dose_row = self._conn.execute(dose_sql, (user_id, target_date)).fetchone()
        return {
            "total_medicines": int(med_row["total_medicines"] or 0),
            "today_scheduled": int(dose_row["total_scheduled"] or 0),
            "taken": int(dose_row["taken"] or 0),
            "pending": int(dose_row["pending"] or 0),
            "skipped": int(dose_row["skipped"] or 0),
            "missed": int(dose_row["missed"] or 0),
        }

    def get_daily_breakdown_sql(
        self,
        user_id: int,
        start_date: str,
        end_date: str,
    ) -> List[Dict[str, Any]]:
        """Declarative GROUP BY SQL query for weekly/daily bar charts."""
        sql = """
        SELECT
            scheduled_date,
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'Taken' THEN 1 ELSE 0 END), 0) AS taken,
            COALESCE(SUM(CASE WHEN status IN ('Pending', 'Snoozed') THEN 1 ELSE 0 END), 0) AS pending,
            COALESCE(SUM(CASE WHEN status = 'Skipped' THEN 1 ELSE 0 END), 0) AS skipped,
            COALESCE(SUM(CASE WHEN status = 'Missed' THEN 1 ELSE 0 END), 0) AS missed
        FROM MedicationSchedules
        WHERE user_id = ? AND scheduled_date BETWEEN ? AND ?
        GROUP BY scheduled_date
        ORDER BY scheduled_date ASC;
        """
        with self._lock:
            rows = self._conn.execute(sql, (user_id, start_date, end_date)).fetchall()
        return [dict(r) for r in rows]
