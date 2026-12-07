"""
Medicine Management View (Module 3).
Allows adding, editing, and deleting medicines inside courses and auto-generates schedules.
"""

from tkinter import messagebox, ttk
from typing import Callable, Dict, Optional
import customtkinter as ctk

from src.bll import (
    ValidationError,
    add_medicine,
    delete_medicine_record,
    update_medicine_record,
)
from src.dal import DatabaseError, DatabaseManager, DuplicateRecordError
from src.gui.theme import PALETTE


class MedicinesView(ctk.CTkFrame):
    """GUI view for managing prescribed medicines within courses."""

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
        self._selected_medicine_id: Optional[int] = None
        self._course_label_to_id: Dict[str, int] = {}
        self._row_map: Dict[str, Dict] = {}

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            header,
            text="Medicine Management",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        ctk.CTkLabel(
            header,
            text="Note: Enter only your own prescribed medication schedule.",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_muted"],
        ).pack(side="right")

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
        for c in range(3):
            grid.columnconfigure(c, weight=1)

        ctk.CTkLabel(grid, text="Course *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=6
        )
        self._course_menu = ctk.CTkOptionMenu(grid, values=["No courses yet"])
        self._course_menu.grid(row=1, column=0, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Medicine Name *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=1, sticky="w", padx=6
        )
        self._name_entry = ctk.CTkEntry(grid, placeholder_text="e.g., Amoxicillin")
        self._name_entry.grid(row=1, column=1, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Dosage *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=0, column=2, sticky="w", padx=6
        )
        self._dosage_entry = ctk.CTkEntry(grid, placeholder_text="e.g., 500 mg or 1 tablet")
        self._dosage_entry.grid(row=1, column=2, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(grid, text="Frequency *", font=ctk.CTkFont(size=12, weight="bold")).grid(
            row=2, column=0, sticky="w", padx=6
        )
        self._freq_menu = ctk.CTkOptionMenu(
            grid,
            values=["Once Daily", "Twice Daily", "Three Times Daily", "Four Times Daily", "Custom"],
        )
        self._freq_menu.set("Twice Daily")
        self._freq_menu.grid(row=3, column=0, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(
            grid, text="Daily Timings (HH:MM, comma-separated) *", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=2, column=1, sticky="w", padx=6)
        self._timings_entry = ctk.CTkEntry(grid, placeholder_text="e.g., 08:00, 20:00")
        self._timings_entry.grid(row=3, column=1, sticky="ew", padx=6, pady=(4, 10))

        ctk.CTkLabel(
            grid, text="Instructions (Optional)", font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=2, column=2, sticky="w", padx=6)
        self._instr_entry = ctk.CTkEntry(grid, placeholder_text="e.g., Take after meals")
        self._instr_entry.grid(row=3, column=2, sticky="ew", padx=6, pady=(4, 10))

        btn_row = ctk.CTkFrame(grid, fg_color="transparent")
        btn_row.grid(row=4, column=0, columnspan=3, sticky="e", padx=6, pady=(2, 2))

        self._save_btn = ctk.CTkButton(
            btn_row,
            text="Add Medicine",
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
            text="Select a medicine row to edit or delete",
            font=ctk.CTkFont(size=12),
            text_color=PALETTE["text_muted"],
            anchor="w",
        ).pack(fill="x", padx=16, pady=(10, 4))

        tree_wrap = ctk.CTkFrame(table_card, fg_color="transparent")
        tree_wrap.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        cols = ("id", "course", "name", "dosage", "freq", "timings", "instr")
        self._tree = ttk.Treeview(
            tree_wrap, columns=cols, show="headings", style="Med.Treeview", selectmode="browse"
        )
        headings = {
            "id": ("ID", 45),
            "course": ("Course", 150),
            "name": ("Medicine", 150),
            "dosage": ("Dosage", 95),
            "freq": ("Frequency", 120),
            "timings": ("Daily Timings", 130),
            "instr": ("Instructions", 170),
        }
        for col_id, (text, width) in headings.items():
            self._tree.heading(col_id, text=text)
            self._tree.column(col_id, width=width, anchor="w")

        self._tree.bind("<<TreeviewSelect>>", self._on_row_select)
        vsb = ttk.Scrollbar(tree_wrap, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def _refresh_course_dropdown(self) -> None:
        courses = self._db.get_courses_by_user(self._user_id)
        self._course_label_to_id.clear()
        if not courses:
            self._course_menu.configure(values=["No courses yet"])
            self._course_menu.set("No courses yet")
            return
        labels = []
        for c in courses:
            label = f"#{c.id} - {c.course_name} ({c.status})"
            self._course_label_to_id[label] = c.id  # type: ignore[assignment]
            labels.append(label)
        current = self._course_menu.get()
        self._course_menu.configure(values=labels)
        if current not in labels:
            self._course_menu.set(labels[0])

    def _on_row_select(self, _event: object) -> None:
        sel = self._tree.selection()
        if not sel:
            return
        row = self._row_map.get(sel[0])
        if not row:
            return
        self._selected_medicine_id = row["medicine_id"]
        for lbl, cid in self._course_label_to_id.items():
            if cid == row["course_id"]:
                self._course_menu.set(lbl)
                break
        self._name_entry.delete(0, "end")
        self._name_entry.insert(0, row["medicine_name"])
        self._dosage_entry.delete(0, "end")
        self._dosage_entry.insert(0, row["dosage"])
        self._freq_menu.set(row["frequency"])
        self._timings_entry.delete(0, "end")
        self._timings_entry.insert(0, row["daily_timings"])
        self._instr_entry.delete(0, "end")
        self._instr_entry.insert(0, row["instructions"] or "")
        self._save_btn.configure(text="Update Medicine")

    def _clear_form(self) -> None:
        self._selected_medicine_id = None
        self._name_entry.delete(0, "end")
        self._dosage_entry.delete(0, "end")
        self._timings_entry.delete(0, "end")
        self._instr_entry.delete(0, "end")
        self._freq_menu.set("Twice Daily")
        self._save_btn.configure(text="Add Medicine")
        self._tree.selection_remove(self._tree.selection())

    def _on_save(self) -> None:
        course_label = self._course_menu.get()
        course_id = self._course_label_to_id.get(course_label)
        if course_id is None:
            messagebox.showwarning("No Course", "Please create a medication course first.")
            return
        try:
            if self._selected_medicine_id is None:
                add_medicine(
                    self._db,
                    user_id=self._user_id,
                    course_id=course_id,
                    medicine_name=self._name_entry.get(),
                    dosage=self._dosage_entry.get(),
                    frequency=self._freq_menu.get(),
                    daily_timings=self._timings_entry.get(),
                    instructions=self._instr_entry.get(),
                )
                messagebox.showinfo("Success", "Medicine added and schedules generated.")
            else:
                update_medicine_record(
                    self._db,
                    user_id=self._user_id,
                    medicine_id=self._selected_medicine_id,
                    medicine_name=self._name_entry.get(),
                    dosage=self._dosage_entry.get(),
                    frequency=self._freq_menu.get(),
                    daily_timings=self._timings_entry.get(),
                    instructions=self._instr_entry.get(),
                )
                messagebox.showinfo("Success", "Medicine updated and future schedules refreshed.")

            self._clear_form()
            self.refresh()
            self._on_data_changed()
        except (ValidationError, DuplicateRecordError, DatabaseError) as exc:
            messagebox.showerror("Validation / Save Error", str(exc))

    def _on_delete(self) -> None:
        if self._selected_medicine_id is None:
            messagebox.showinfo("Select Medicine", "Please select a medicine row to delete.")
            return
        if not messagebox.askyesno(
            "Confirm Delete",
            "Deleting this medicine will remove its schedules and history. Continue?",
        ):
            return
        try:
            delete_medicine_record(self._db, self._user_id, self._selected_medicine_id)
            self._clear_form()
            self.refresh()
            self._on_data_changed()
        except (ValidationError, DatabaseError) as exc:
            messagebox.showerror("Delete Error", str(exc))

    def refresh(self) -> None:
        self._refresh_course_dropdown()
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._row_map.clear()

        meds = self._db.get_medicines_by_user(self._user_id)
        for m in meds:
            iid = self._tree.insert(
                "",
                "end",
                values=(
                    m["medicine_id"],
                    m["course_name"],
                    m["medicine_name"],
                    m["dosage"],
                    m["frequency"],
                    m["daily_timings"],
                    m["instructions"] or "-",
                ),
            )
            self._row_map[iid] = m
