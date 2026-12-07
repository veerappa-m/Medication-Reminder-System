"""
Medication Course Management View (Module 2).
Supports creating, editing, deleting, and filtering Active/Completed courses.
"""

from datetime import date
from tkinter import messagebox, ttk
from typing import Callable, Dict, Optional
import customtkinter as ctk

from src.bll import (
    ValidationError,
    add_course,
    delete_course_record,
    filter_courses_by_status,
    update_course_record,
)
from src.dal import DatabaseError, DatabaseManager, DuplicateRecordError
from src.gui.theme import PALETTE
from src.models import MedicationCourse


class CoursesView(ctk.CTkFrame):
    """GUI view for managing medication courses."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        user_id: int,
        on_data_changed: Callable[[], None],
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._db = db
        self._user_id = user_id
        self._on_data_changed = on_data_changed
        self._selected_course_id: Optional[int] = None
        self._row_map: Dict[str, MedicationCourse] = {}

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            header,
            text="Medication Courses",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        self._status_filter = ctk.CTkSegmentedButton(
            header,
            values=["All", "Active", "Completed"],
            command=lambda _v: self.refresh(),
            fg_color="#E2E8F0",
            unselected_color="#E2E8F0",
            unselected_hover_color="#CBD5E1",
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            text_color=PALETTE["text_primary"],
        )
        self._status_filter.set("All")
        self._status_filter.pack(side="right")

        # Form Card
        form_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        form_card.pack(fill="x", pady=(0, 14))

        grid = ctk.CTkFrame(form_card, fg_color="transparent")
        grid.pack(fill="x", padx=16, pady=14)
        for c in range(4):
            grid.columnconfigure(c, weight=1)

        ctk.CTkLabel(grid, text="Course Name *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=6
        )
        self._name_entry = ctk.CTkEntry(grid, placeholder_text="e.g., Antibiotic Therapy")
        self._name_entry.grid(row=1, column=0, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(
            grid, text="Start Date (YYYY-MM-DD) *", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=1, sticky="w", padx=6)
        self._start_entry = ctk.CTkEntry(grid, placeholder_text="YYYY-MM-DD")
        self._start_entry.insert(0, date.today().strftime("%Y-%m-%d"))
        self._start_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Duration (Days) *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=2, sticky="w", padx=6
        )
        self._duration_entry = ctk.CTkEntry(grid, placeholder_text="e.g., 7")
        self._duration_entry.grid(row=1, column=2, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Status", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=3, sticky="w", padx=6
        )
        self._status_combo = ctk.CTkOptionMenu(grid, values=["Active", "Completed"])
        self._status_combo.set("Active")
        self._status_combo.grid(row=1, column=3, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Notes / Description", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=2, column=0, sticky="w", padx=6
        )
        self._desc_entry = ctk.CTkEntry(
            grid, placeholder_text="Optional notes (e.g., Prescribed by Dr. Rao)"
        )
        self._desc_entry.grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=(4, 4))

        btn_row = ctk.CTkFrame(grid, fg_color="transparent")
        btn_row.grid(row=3, column=2, columnspan=2, sticky="e", padx=6, pady=(4, 4))

        self._save_btn = ctk.CTkButton(
            btn_row,
            text="Add Course",
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            command=self._on_save,
        )
        self._save_btn.pack(side="left", padx=4)

        ctk.CTkButton(
            btn_row,
            text="Clear",
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            width=80,
            command=self._clear_form,
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_row,
            text="Delete Selected",
            fg_color=PALETTE["danger"],
            hover_color="#B91C1C",
            command=self._on_delete,
        ).pack(side="left", padx=(4, 0))

        # Courses Table Card
        table_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        table_card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            table_card,
            text="Click a row to load it into the editor above",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_muted"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(10, 4))

        tree_wrap = ctk.CTkFrame(table_card, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        cols = ("id", "name", "start", "end", "days", "status", "desc")
        self._tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", style="Med.Treeview", selectmode="browse"
        )
        headings = {
            "id": ("ID", 50),
            "name": ("Course Name", 190),
            "start": ("Start Date", 100),
            "end": ("End Date", 100),
            "days": ("Duration", 80),
            "status": ("Status", 95),
            "desc": ("Description", 210),
        }
        for col_id, (text, width) in headings.items():
            self._tree.heading(col_id, text=text)
            self._tree.column(col_id, width=width, anchor="w")

        self._tree.bind("<<TreeviewSelect>>", self._on_row_select)
        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _on_row_select(self, _event: object) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        course = self._row_map.get(sel[0])
        if course is None:
            return
        self._selected_course_id = course.id
        self._name_entry.delete(0, "end")
        self._name_entry.insert(0, course.course_name)
        self._start_entry.delete(0, "end")
        self._start_entry.insert(0, course.start_date)
        self._duration_entry.delete(0, "end")
        self._duration_entry.insert(0, str(course.duration_days))
        self._desc_entry.delete(0, "end")
        self._desc_entry.insert(0, course.description)
        self._status_combo.set(course.status)
        self._save_btn.configure(text="Update Course")

    def _clear_form(self) -> None:
        self._selected_course_id = None
        self._name_entry.delete(0, "end")
        self._start_entry.delete(0, "end")
        self._start_entry.insert(0, date.today().strftime("%Y-%m-%d"))
        self._duration_entry.delete(0, "end")
        self._desc_entry.delete(0, "end")
        self._status_combo.set("Active")
        self._save_btn.configure(text="Add Course")
        self._tree.selection_remove(self._tree.selection())

    def _on_save(self) -> None:
        try:
            name = self._name_entry.get()
            start = self._start_entry.get()
            duration = self._duration_entry.get()
            desc = self._desc_entry.get()
            status = self._status_combo.get()

            if self._selected_course_id is None:
                add_course(
                    self._db,
                    user_id=self._user_id,
                    course_name=name,
                    start_date=start,
                    duration_days=duration,
                    description=desc,
                )
                messagebox.showinfo("Success", "Medication course created.")
            else:
                update_course_record(
                    self._db,
                    user_id=self._user_id,
                    course_id=self._selected_course_id,
                    course_name=name,
                    start_date=start,
                    duration_days=duration,
                    description=desc,
                    status=status,
                )
                messagebox.showinfo("Success", "Medication course updated.")

            self._clear_form()
            self.refresh()
            self._on_data_changed()
        except (ValidationError, DuplicateRecordError, DatabaseError) as exc:
            messagebox.showerror("Validation / Save Error", str(exc))

    def _on_delete(self) -> None:
        if self._selected_course_id is None:
            messagebox.showinfo("Select Course", "Please select a course row to delete.")
            return
        if not messagebox.askyesno(
            "Confirm Delete",
            "Deleting this course will also delete its medicines and schedules. Continue?",
        ):
            return
        try:
            delete_course_record(self._db, self._user_id, self._selected_course_id)
            self._clear_form()
            self.refresh()
            self._on_data_changed()
        except (ValidationError, DatabaseError) as exc:
            messagebox.showerror("Delete Error", str(exc))

    def refresh(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._row_map.clear()

        courses = self._db.get_courses_by_user(self._user_id)
        filtered = filter_courses_by_status(courses, self._status_filter.get())
        for c in filtered:
            iid = self._tree.insert(
                "",
                "end",
                values=(
                    c.id,
                    c.course_name,
                    c.start_date,
                    c.end_date,
                    f"{c.duration_days} days",
                    c.status,
                    c.description or "-",
                ),
            )
            self._row_map[iid] = c
