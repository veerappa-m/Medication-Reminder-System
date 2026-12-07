"""
Smart Reminder Center View (Module 4).
Displays active, snoozed, and missed reminders, allows Taken/Skip/Snooze (10 min),
and provides an instant 'Test Reminder' button.
"""

from datetime import date
from tkinter import messagebox, ttk
from typing import Callable, Dict
import customtkinter as ctk

from src.bll import filter_reminders_by_status, sort_schedules_chronologically
from src.dal import DatabaseManager
from src.gui.theme import PALETTE
from src.models import Reminder


class RemindersView(ctk.CTkFrame):
    """GUI view for managing medication reminders and missed-dose notifications."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        user_id: int,
        on_dose_action: Callable[[Reminder, str], None],
        on_test_reminder: Callable[[], None],
        on_check_now: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._db = db
        self._user_id = user_id
        self._on_dose_action = on_dose_action
        self._on_test_reminder = on_test_reminder
        self._on_check_now = on_check_now
        self._row_map: Dict[str, Reminder] = {}

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            header,
            text="Smart Reminder Center",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        btns = ctk.CTkFrame(header, fg_color="transparent")
        btns.pack(side="right")

        ctk.CTkButton(
            btns,
            text="Check Due Now",
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            command=self._on_check_now,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Test Reminder Popup",
            fg_color=PALETTE["warning"],
            hover_color="#B45309",
            command=self._on_test_reminder,
        ).pack(side="left")

        # Missed notifications card
        self._missed_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["danger_soft"],
            corner_radius=12,
            border_width=1,
            border_color="#FCA5A5",
        )
        self._missed_card.pack(fill="x", pady=(0, 14))

        self._missed_title = ctk.CTkLabel(
            self._missed_card,
            text="Missed Medication Notifications",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=PALETTE["danger"],
            anchor="w",
        )
        self._missed_title.pack(fill="x", padx=16, pady=(10, 4))

        self._missed_body = ctk.CTkLabel(
            self._missed_card,
            text="No missed doses recorded.",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_primary"],
            justify="left",
            anchor="w",
        )
        self._missed_body.pack(fill="x", padx=16, pady=(0, 10))

        # Queue table card
        queue_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        queue_card.pack(fill="both", expand=True)

        top = ctk.CTkFrame(queue_card, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 8))

        self._filter_seg = ctk.CTkSegmentedButton(
            top,
            values=["Pending & Snoozed", "All Today", "Missed"],
            command=lambda _v: self.refresh(),
            fg_color="#E2E8F0",
            unselected_color="#E2E8F0",
            unselected_hover_color="#CBD5E1",
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            text_color=PALETTE["text_primary"],
        )
        self._filter_seg.set("Pending & Snoozed")
        self._filter_seg.pack(side="left")

        act_bar = ctk.CTkFrame(top, fg_color="transparent")
        act_bar.pack(side="right")

        ctk.CTkButton(
            act_bar,
            text="Taken",
            width=90,
            fg_color=PALETTE["success"],
            hover_color="#15803D",
            command=lambda: self._act("Taken"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            act_bar,
            text="Snooze 10m",
            width=105,
            fg_color=PALETTE["warning"],
            hover_color="#B45309",
            command=lambda: self._act("Snoozed"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            act_bar,
            text="Skip",
            width=80,
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            command=lambda: self._act("Skipped"),
        ).pack(side="left", padx=(4, 0))

        tree_wrap = ctk.CTkFrame(queue_card, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        cols = ("date", "time", "medicine", "dosage", "status", "snooze", "instructions")
        self._tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", style="Med.Treeview", selectmode="browse"
        )
        headings = {
            "date": ("Date", 95),
            "time": ("Time", 70),
            "medicine": ("Medicine", 160),
            "dosage": ("Dosage", 95),
            "status": ("Status", 95),
            "snooze": ("Snoozed Until", 130),
            "instructions": ("Instructions", 180),
        }
        for cid, (lbl, w) in headings.items():
            self._tree.heading(cid, text=lbl)
            self._tree.column(cid, width=w, anchor="w")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _act(self, action: str) -> None:
        sel = self._tree.selection()
        if not sel:
            messagebox.showinfo("Select Reminder", "Select a reminder row first.")
            return
        rem = self._row_map.get(sel[0])
        if rem is not None:
            self._on_dose_action(rem, action)

    def refresh(self) -> None:
        today_str = date.today().strftime("%Y-%m-%d")
        all_today = sort_schedules_chronologically(
            self._db.get_schedules_by_user(self._user_id, target_date=today_str)
        )
        all_missed = filter_reminders_by_status(
            self._db.get_schedules_by_user(self._user_id), ["Missed"]
        )

        if all_missed:
            recent = all_missed[-3:]
            summary_lines = [
                f"- {m.scheduled_date} {m.scheduled_time}: {m.medicine_name} ({m.dosage})"
                for m in reversed(recent)
            ]
            self._missed_body.configure(
                text=f"Total missed doses: {len(all_missed)}\n" + "\n".join(summary_lines)
            )
        else:
            self._missed_body.configure(text="Great job! No missed doses recorded.")

        mode = self._filter_seg.get()
        if mode == "Pending & Snoozed":
            rows = filter_reminders_by_status(all_today, ["Pending", "Snoozed"])
        elif mode == "Missed":
            rows = all_missed
        else:
            rows = all_today

        for item in self._tree.get_children():
            self._tree.delete(item)
        self._row_map.clear()

        for rem in rows:
            iid = self._tree.insert(
                "",
                "end",
                values=(
                    rem.scheduled_date,
                    rem.scheduled_time,
                    rem.medicine_name,
                    rem.dosage,
                    rem.status,
                    rem.snooze_until[11:16] if rem.snooze_until else "-",
                    rem.instructions or "-",
                ),
            )
            self._row_map[iid] = rem
