"""
Medication Dashboard View (Module 5).
Displays the 6 required KPI cards, missed-dose alerts, today's schedule table,
and quick Taken / Skip / Snooze / Test Reminder actions.
"""

from datetime import datetime
from tkinter import messagebox, ttk
from typing import Callable, Dict
import customtkinter as ctk

from src.bll import calculate_user_statistics, sort_schedules_chronologically
from src.dal import DatabaseManager
from src.gui.theme import PALETTE, StatCard
from src.models import Reminder


class DashboardView(ctk.CTkFrame):
    """Main overview screen showing live adherence stats and today's doses."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        user_id: int,
        on_dose_action: Callable[[Reminder, str], None],
        on_test_reminder: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._db = db
        self._user_id = user_id
        self._on_dose_action = on_dose_action
        self._on_test_reminder = on_test_reminder
        self._row_map: Dict[str, Reminder] = {}

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 14))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left")

        ctk.CTkLabel(
            title_col,
            text="Medication Dashboard",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(anchor="w")

        self._date_lbl = ctk.CTkLabel(
            title_col,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_muted"],
        )
        self._date_lbl.pack(anchor="w")

        btn_col = ctk.CTkFrame(header, fg_color="transparent")
        btn_col.pack(side="right")

        ctk.CTkButton(
            btn_col,
            text="Test Reminder",
            fg_color=PALETTE["warning"],
            hover_color="#B45309",
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_test_reminder,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btn_col,
            text="Refresh",
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.refresh,
        ).pack(side="left")

        # Missed dose alert banner (packed dynamically when missed > 0)
        self._missed_banner = ctk.CTkFrame(
            self,
            fg_color=PALETTE["danger_soft"],
            corner_radius=10,
            border_width=1,
            border_color="#FCA5A5",
        )
        self._missed_lbl = ctk.CTkLabel(
            self._missed_banner,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=PALETTE["danger"],
            anchor="w",
        )
        self._missed_lbl.pack(fill="x", padx=16, pady=10)

        # 6 KPI cards in a 3x2 grid
        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="x", pady=(0, 10))
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="kpi")

        self._card_total = StatCard(grid, "Total Medicines", "0", PALETTE["primary"])
        self._card_today = StatCard(grid, "Today's Scheduled Doses", "0", "#0284C7")
        self._card_taken = StatCard(grid, "Medicines Taken", "0", PALETTE["success"])
        self._card_pending = StatCard(grid, "Pending Medicines", "0", PALETTE["warning"])
        self._card_skipped = StatCard(grid, "Skipped Medicines", "0", PALETTE["neutral"])
        self._card_missed = StatCard(grid, "Missed Doses", "0", PALETTE["danger"])

        cards = [
            self._card_total,
            self._card_today,
            self._card_taken,
            self._card_pending,
            self._card_skipped,
            self._card_missed,
        ]
        for idx, card in enumerate(cards):
            card.grid(row=idx // 3, column=idx % 3, sticky="nsew", padx=5, pady=4)

        # Today's schedule table card
        table_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        table_card.pack(fill="both", expand=True)

        top_bar = ctk.CTkFrame(table_card, fg_color="transparent")
        top_bar.pack(fill="x", padx=16, pady=(14, 8))

        ctk.CTkLabel(
            top_bar,
            text="Today's Scheduled Doses",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        action_bar = ctk.CTkFrame(top_bar, fg_color="transparent")
        action_bar.pack(side="right")

        ctk.CTkButton(
            action_bar,
            text="Mark Taken",
            width=100,
            height=30,
            fg_color=PALETTE["success"],
            hover_color="#15803D",
            command=lambda: self._act_on_selected("Taken"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            action_bar,
            text="Snooze 10m",
            width=100,
            height=30,
            fg_color=PALETTE["warning"],
            hover_color="#B45309",
            command=lambda: self._act_on_selected("Snoozed"),
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            action_bar,
            text="Skip",
            width=80,
            height=30,
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            command=lambda: self._act_on_selected("Skipped"),
        ).pack(side="left", padx=(4, 0))

        tree_wrap = ctk.CTkFrame(table_card, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        cols = ("time", "medicine", "dosage", "course", "status", "instructions")
        self._tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", style="Med.Treeview", selectmode="browse"
        )
        headings = {
            "time": ("Time", 80),
            "medicine": ("Medicine", 170),
            "dosage": ("Dosage", 100),
            "course": ("Course", 150),
            "status": ("Status", 100),
            "instructions": ("Instructions", 200),
        }
        for col_id, (label, width) in headings.items():
            self._tree.heading(col_id, text=label)
            self._tree.column(col_id, width=width, anchor="w")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _act_on_selected(self, action: str) -> None:
        selected = self._tree.selection()
        if not selected:
            messagebox.showinfo("Select Dose", "Please select a scheduled dose from the table first.")
            return
        reminder = self._row_map.get(selected[0])
        if reminder is not None:
            self._on_dose_action(reminder, action)

    def refresh(self) -> None:
        now = datetime.now()
        today_str = now.strftime("%Y-%m-%d")
        self._date_lbl.configure(
            text=f"Overview for {now.strftime('%A, %d %B %Y')}  |  Last updated {now.strftime('%H:%M:%S')}"
        )

        stats = calculate_user_statistics(self._db, self._user_id, today_str)
        self._card_total.set_value(stats["total_medicines"])
        self._card_today.set_value(stats["today_scheduled"])
        self._card_taken.set_value(stats["taken"])
        self._card_pending.set_value(stats["pending"])
        self._card_skipped.set_value(stats["skipped"])
        self._card_missed.set_value(stats["missed"])

        if stats["missed"] > 0:
            self._missed_lbl.configure(
                text=f"Missed Dose Alert: You have {stats['missed']} missed dose(s) recorded today."
            )
            if not self._missed_banner.winfo_ismapped():
                self._missed_banner.pack(fill="x", pady=(0, 12), before=self._card_total.master)
        else:
            self._missed_banner.pack_forget()

        for item in self._tree.get_children():
            self._tree.delete(item)
        self._row_map.clear()

        schedules = sort_schedules_chronologically(
            self._db.get_schedules_by_user(self._user_id, target_date=today_str)
        )
        for rem in schedules:
            status_display = rem.status
            if rem.status == "Snoozed" and rem.snooze_until:
                status_display = f"Snoozed ({rem.snooze_until[11:16]})"
            iid = self._tree.insert(
                "",
                "end",
                values=(
                    rem.scheduled_time,
                    rem.medicine_name,
                    rem.dosage,
                    rem.course_name,
                    status_display,
                    rem.instructions or "-",
                ),
            )
            self._row_map[iid] = rem
