"""
Main Application Window (Presentation Layer Coordinator).
Handles sidebar navigation, session state, periodic reminder polling via .after(),
ReminderPopup triggers, and Logout events.
"""

from tkinter import messagebox
from typing import Dict, Optional
import customtkinter as ctk

from src.bll import ValidationError, record_medication_action
from src.dal import DatabaseError, DatabaseManager
from src.gui.analytics_view import AnalyticsView
from src.gui.courses_view import CoursesView
from src.gui.dashboard_view import DashboardView
from src.gui.history_view import HistoryView
from src.gui.login_view import LoginView
from src.gui.medicines_view import MedicinesView
from src.gui.reminder_popup import ReminderPopup
from src.gui.reminders_view import RemindersView
from src.gui.theme import PALETTE, configure_treeview_style
from src.models import Reminder, User
from src.services import ReminderService


class TakeYourMedsApp(ctk.CTk):
    """Root CustomTkinter application window."""

    POLL_INTERVAL_MS = 15_000  # Check due reminders every 15 seconds

    def __init__(self, db_path: str = "data/take_your_meds.db") -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        configure_treeview_style()

        self.title("Take Your Meds – Smart Medication Reminder & Tracking System")
        self.geometry("1220x760")
        self.minsize(1040, 660)
        self.configure(fg_color=PALETTE["bg_canvas"])

        self._db = DatabaseManager(db_path=db_path)
        self._reminder_service = ReminderService(self._db, missed_grace_minutes=30)
        self._current_user: Optional[User] = None
        self._poll_job: Optional[str] = None

        self._shell_frame: Optional[ctk.CTkFrame] = None
        self._content_frame: Optional[ctk.CTkFrame] = None
        self._views: Dict[str, ctk.CTkFrame] = {}
        self._nav_buttons: Dict[str, ctk.CTkButton] = {}
        self._active_tab = "Dashboard"

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._show_login()

    def _clear_root(self) -> None:
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
            self._poll_job = None
        for child in self.winfo_children():
            child.destroy()
        self._views.clear()
        self._nav_buttons.clear()

    def _show_login(self) -> None:
        self._clear_root()
        self._current_user = None
        login = LoginView(self, db=self._db, on_login_success=self._on_login_success)
        login.pack(fill="both", expand=True)

    def _on_login_success(self, user: User) -> None:
        self._current_user = user
        self._reminder_service.reset_session_notifications()
        self._build_authenticated_shell()
        self._run_reminder_check(silent_missed=False)
        self._schedule_next_poll()

    def _build_authenticated_shell(self) -> None:
        assert self._current_user is not None and self._current_user.id is not None
        self._clear_root()

        self._shell_frame = ctk.CTkFrame(self, fg_color=PALETTE["bg_canvas"])
        self._shell_frame.pack(fill="both", expand=True)

        # Sidebar
        sidebar = ctk.CTkFrame(
            self._shell_frame, width=230, fg_color=PALETTE["bg_sidebar"], corner_radius=0
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(24, 18))

        ctk.CTkLabel(
            brand,
            text="Take Your Meds",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#FFFFFF",
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            brand,
            text="Smart Adherence Tracker",
            font=ctk.CTkFont(size=11),
            text_color="#94A3B8",
            anchor="w",
        ).pack(fill="x")

        user_box = ctk.CTkFrame(sidebar, fg_color="#1E293B", corner_radius=10)
        user_box.pack(fill="x", padx=14, pady=(0, 18))
        ctk.CTkLabel(
            user_box,
            text=self._current_user.full_name,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#F8FAFC",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(8, 0))
        ctk.CTkLabel(
            user_box,
            text=f"@{self._current_user.username}",
            font=ctk.CTkFont(size=11),
            text_color="#5EEAD4",
            anchor="w",
        ).pack(fill="x", padx=12, pady=(0, 8))

        nav_items = [
            "Dashboard",
            "Courses",
            "Medicines",
            "Reminders",
            "History",
            "Analytics",
        ]
        for name in nav_items:
            btn = ctk.CTkButton(
                sidebar,
                text=f"  {name}",
                height=40,
                anchor="w",
                corner_radius=8,
                fg_color="transparent",
                hover_color=PALETTE["bg_sidebar_hover"],
                text_color="#E2E8F0",
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                command=lambda n=name: self.switch_tab(n),
            )
            btn.pack(fill="x", padx=14, pady=3)
            self._nav_buttons[name] = btn

        ctk.CTkButton(
            sidebar,
            text="Logout",
            height=38,
            fg_color="#334155",
            hover_color=PALETTE["danger"],
            text_color="#FFFFFF",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._on_logout,
        ).pack(side="bottom", fill="x", padx=14, pady=20)

        # Main Content Area
        self._content_frame = ctk.CTkFrame(self._shell_frame, fg_color="transparent")
        self._content_frame.pack(side="left", fill="both", expand=True, padx=22, pady=18)

        uid = self._current_user.id
        self._views["Dashboard"] = DashboardView(
            self._content_frame,
            db=self._db,
            user_id=uid,
            on_dose_action=self._handle_dose_action,
            on_test_reminder=self._trigger_test_reminder,
        )
        self._views["Courses"] = CoursesView(
            self._content_frame,
            db=self._db,
            user_id=uid,
            on_data_changed=self._refresh_all_views,
        )
        self._views["Medicines"] = MedicinesView(
            self._content_frame,
            db=self._db,
            user_id=uid,
            on_data_changed=self._refresh_all_views,
        )
        self._views["Reminders"] = RemindersView(
            self._content_frame,
            db=self._db,
            user_id=uid,
            on_dose_action=self._handle_dose_action,
            on_test_reminder=self._trigger_test_reminder,
            on_check_now=lambda: self._run_reminder_check(silent_missed=False),
        )
        self._views["History"] = HistoryView(
            self._content_frame, db=self._db, user_id=uid
        )
        self._views["Analytics"] = AnalyticsView(
            self._content_frame, db=self._db, user_id=uid
        )

        self.switch_tab("Dashboard")

    def switch_tab(self, tab_name: str) -> None:
        self._active_tab = tab_name
        for name, btn in self._nav_buttons.items():
            if name == tab_name:
                btn.configure(fg_color=PALETTE["primary"], text_color="#FFFFFF")
            else:
                btn.configure(fg_color="transparent", text_color="#E2E8F0")

        for view in self._views.values():
            view.pack_forget()

        target = self._views[tab_name]
        if hasattr(target, "refresh"):
            target.refresh()  # type: ignore[attr-defined]
        target.pack(fill="both", expand=True)

    def _refresh_all_views(self) -> None:
        current = self._views.get(self._active_tab)
        if current and hasattr(current, "refresh"):
            current.refresh()  # type: ignore[attr-defined]

    def _handle_dose_action(self, reminder: Reminder, action: str) -> None:
        if self._current_user is None or self._current_user.id is None:
            return
        if reminder.id is None:
            # Virtual demo reminder from Test Reminder button
            messagebox.showinfo(
                "Test Reminder Action",
                f"Test action '{action}' simulated for {reminder.medicine_name}. "
                "Add a medicine to record live schedule actions.",
            )
            return
        try:
            record_medication_action(
                self._db,
                user_id=self._current_user.id,
                schedule_id=reminder.id,
                action=action,
                snooze_minutes=10,
            )
            self._reminder_service.clear_notification_for_schedule(reminder.id)
            self._refresh_all_views()
            if action == "Snoozed":
                messagebox.showinfo(
                    "Snoozed",
                    f"{reminder.medicine_name} snoozed for 10 minutes.",
                )
        except (ValidationError, DatabaseError) as exc:
            messagebox.showwarning("Action Notice", str(exc))

    def _trigger_test_reminder(self) -> None:
        if self._current_user is None or self._current_user.id is None:
            return
        test_rem = self._reminder_service.build_test_reminder(self._current_user.id)
        ReminderPopup(
            self,
            reminder=test_rem,
            on_action=self._handle_dose_action,
            is_test=(test_rem.id is None),
        )

    def _run_reminder_check(self, silent_missed: bool = True) -> None:
        if self._current_user is None or self._current_user.id is None:
            return
        result = self._reminder_service.evaluate_user_reminders(self._current_user.id)
        if result["newly_missed"] or result["due"]:
            self._refresh_all_views()

        if result["newly_missed"] and not silent_missed:
            names = ", ".join(r.medicine_name for r in result["newly_missed"])
            messagebox.showwarning(
                "Missed Medication Alert",
                f"The following scheduled dose(s) passed the grace window and were marked Missed:\n{names}",
            )

        for rem in result["due"]:
            ReminderPopup(self, reminder=rem, on_action=self._handle_dose_action, is_test=False)

    def _schedule_next_poll(self) -> None:
        self._poll_job = self.after(self.POLL_INTERVAL_MS, self._poll_tick)

    def _poll_tick(self) -> None:
        self._run_reminder_check(silent_missed=True)
        if self._current_user is not None:
            self._schedule_next_poll()

    def _on_logout(self) -> None:
        self._show_login()

    def _on_close(self) -> None:
        if self._poll_job is not None:
            self.after_cancel(self._poll_job)
        self._db.close()
        self.destroy()
