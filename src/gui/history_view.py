"""
Medication History View (Module 6).
Supports daily & weekly views, live medicine-name search, date & status filtering,
and CSV export.
"""

from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk
from typing import List
import customtkinter as ctk

from src.bll import export_history_to_csv, filter_history_records
from src.bll.validators import ValidationError, validate_date_str
from src.dal import DatabaseManager
from src.gui.theme import PALETTE
from src.models import MedicationHistory


class HistoryView(ctk.CTkFrame):
    """GUI view for browsing, searching, filtering, and exporting medication history."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        user_id: int,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._db = db
        self._user_id = user_id
        self._current_records: List[MedicationHistory] = []

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            header,
            text="Medication History",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Export CSV",
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            command=self._on_export,
        ).pack(side="right")

        # Filter bar card
        filter_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        filter_card.pack(fill="x", pady=(0, 14))

        row = ctk.CTkFrame(filter_card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=12)

        self._search_entry = ctk.CTkEntry(
            row, placeholder_text="Search medicine name...", width=210
        )
        self._search_entry.pack(side="left", padx=(0, 8))
        self._search_entry.bind("<KeyRelease>", lambda _e: self.refresh())

        self._status_menu = ctk.CTkOptionMenu(
            row,
            values=["All", "Taken", "Skipped", "Missed", "Snoozed"],
            width=120,
            command=lambda _v: self.refresh(),
        )
        self._status_menu.set("All")
        self._status_menu.pack(side="left", padx=6)

        self._range_menu = ctk.CTkOptionMenu(
            row,
            values=["All Dates", "Today (Daily)", "Last 7 Days (Weekly)", "Specific Date"],
            width=165,
            command=self._on_range_change,
        )
        self._range_menu.set("All Dates")
        self._range_menu.pack(side="left", padx=6)

        self._date_entry = ctk.CTkEntry(row, placeholder_text="YYYY-MM-DD", width=115)
        self._date_entry.pack(side="left", padx=6)
        self._date_entry.configure(state="disabled")

        ctk.CTkButton(
            row,
            text="Apply",
            width=80,
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            command=self.refresh,
        ).pack(side="left", padx=6)

        ctk.CTkButton(
            row,
            text="Reset",
            width=75,
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            command=self._on_reset,
        ).pack(side="left", padx=(4, 0))

        # History table card
        table_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        table_card.pack(fill="both", expand=True)

        self._count_lbl = ctk.CTkLabel(
            table_card,
            text="0 records",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_muted"],
            anchor="w",
        )
        self._count_lbl.pack(fill="x", padx=16, pady=(10, 4))

        tree_wrap = ctk.CTkFrame(table_card, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        cols = ("action_time", "medicine", "dosage", "sched_date", "sched_time", "action", "notes")
        self._tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", style="Med.Treeview", selectmode="browse"
        )
        headings = {
            "action_time": ("Action Time", 145),
            "medicine": ("Medicine", 150),
            "dosage": ("Dosage", 90),
            "sched_date": ("Scheduled Date", 105),
            "sched_time": ("Time", 65),
            "action": ("Status", 85),
            "notes": ("Notes", 200),
        }
        for cid, (lbl, w) in headings.items():
            self._tree.heading(cid, text=lbl)
            self._tree.column(cid, width=w, anchor="w")

        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _on_range_change(self, val: str) -> None:
        if val == "Specific Date":
            self._date_entry.configure(state="normal")
            if not self._date_entry.get().strip():
                self._date_entry.insert(0, date.today().strftime("%Y-%m-%d"))
        else:
            self._date_entry.configure(state="disabled")
        self.refresh()

    def _on_reset(self) -> None:
        self._search_entry.delete(0, "end")
        self._status_menu.set("All")
        self._range_menu.set("All Dates")
        self._date_entry.configure(state="normal")
        self._date_entry.delete(0, "end")
        self._date_entry.configure(state="disabled")
        self.refresh()

    def _on_export(self) -> None:
        if not self._current_records:
            messagebox.showinfo("No Data", "There are no history records to export.")
            return
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile="medication_history.csv",
        )
        if not file_path:
            return
        count = export_history_to_csv(self._current_records, file_path)
        messagebox.showinfo("Exported", f"Exported {count} record(s) to {file_path}")

    def refresh(self) -> None:
        range_mode = self._range_menu.get()
        today = date.today()
        start_date = None
        end_date = None
        specific_date = None

        if range_mode == "Today (Daily)":
            start_date = today.strftime("%Y-%m-%d")
            end_date = start_date
        elif range_mode == "Last 7 Days (Weekly)":
            start_date = (today - timedelta(days=6)).strftime("%Y-%m-%d")
            end_date = today.strftime("%Y-%m-%d")
        elif range_mode == "Specific Date":
            raw_date = self._date_entry.get().strip()
            if raw_date:
                try:
                    specific_date = validate_date_str(raw_date, "Filter Date")
                    start_date = specific_date
                    end_date = specific_date
                except ValidationError as exc:
                    messagebox.showerror("Invalid Date", str(exc))
                    return

        # Declarative SQL retrieval + Functional filtering
        raw_records = self._db.get_history_by_user(
            self._user_id, start_date=start_date, end_date=end_date
        )
        filtered = filter_history_records(
            raw_records,
            search_text=self._search_entry.get(),
            status=self._status_menu.get(),
            target_date=specific_date,
        )
        self._current_records = filtered
        self._count_lbl.configure(text=f"Showing {len(filtered)} record(s)")

        for item in self._tree.get_children():
            self._tree.delete(item)
        for rec in filtered:
            self._tree.insert(
                "",
                "end",
                values=(
                    rec.action_time,
                    rec.medicine_name,
                    rec.dosage,
                    rec.scheduled_date,
                    rec.scheduled_time,
                    rec.action,
                    rec.notes or "-",
                ),
            )
