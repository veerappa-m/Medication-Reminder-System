"""
Event-driven Reminder Popup Dialog.
Provides Taken, Skip, and Snooze (10 minutes) interactive buttons.
"""

from typing import Callable
import customtkinter as ctk

from src.gui.theme import PALETTE
from src.models import Reminder


class ReminderPopup(ctk.CTkToplevel):
    """Modal reminder alert window displayed when a medication dose is due or tested."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        reminder: Reminder,
        on_action: Callable[[Reminder, str], None],
        is_test: bool = False,
    ) -> None:
        super().__init__(master)
        self._reminder = reminder
        self._on_action = on_action

        self.title("Medication Reminder - Take Your Meds")
        self.geometry("460x360")
        self.resizable(False, False)
        self.configure(fg_color=PALETTE["bg_canvas"])
        self.transient(master)
        self.lift()
        self.focus_force()
        self.grab_set()

        card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=14,
            border_width=1,
            border_color=PALETTE["border"],
        )
        card.pack(fill="both", expand=True, padx=18, pady=18)

        badge_text = "TEST REMINDER PREVIEW" if is_test else "MEDICATION DUE NOW"
        badge_bg = PALETTE["warning_soft"] if is_test else PALETTE["primary_soft"]
        badge_fg = PALETTE["warning"] if is_test else PALETTE["primary_hover"]

        badge = ctk.CTkLabel(
            card,
            text=f"  {badge_text}  ",
            fg_color=badge_bg,
            text_color=badge_fg,
            corner_radius=8,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            height=26,
        )
        badge.pack(anchor="w", padx=20, pady=(18, 8))

        med_lbl = ctk.CTkLabel(
            card,
            text=reminder.medicine_name,
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        med_lbl.pack(fill="x", padx=20)

        details_text = (
            f"Dosage: {reminder.dosage}\n"
            f"Scheduled: {reminder.scheduled_date} at {reminder.scheduled_time}\n"
            f"Course: {reminder.course_name or 'General'}"
        )
        details_lbl = ctk.CTkLabel(
            card,
            text=details_text,
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color=PALETTE["text_secondary"],
            justify="left",
            anchor="w",
        )
        details_lbl.pack(fill="x", padx=20, pady=(8, 6))

        instr_box = ctk.CTkFrame(card, fg_color=PALETTE["neutral_soft"], corner_radius=8)
        instr_box.pack(fill="x", padx=20, pady=(4, 16))
        instr_lbl = ctk.CTkLabel(
            instr_box,
            text=f"Instructions: {reminder.instructions or 'No special instructions.'}",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_primary"],
            wraplength=370,
            justify="left",
            anchor="w",
        )
        instr_lbl.pack(fill="x", padx=12, pady=8)

        btn_row = ctk.CTkFrame(card, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(4, 18))

        ctk.CTkButton(
            btn_row,
            text="Taken",
            fg_color=PALETTE["success"],
            hover_color="#15803D",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=lambda: self._handle("Taken"),
        ).pack(side="left", expand=True, fill="x", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="Snooze (10m)",
            fg_color=PALETTE["warning"],
            hover_color="#B45309",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=lambda: self._handle("Snoozed"),
        ).pack(side="left", expand=True, fill="x", padx=6)

        ctk.CTkButton(
            btn_row,
            text="Skip",
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=lambda: self._handle("Skipped"),
        ).pack(side="left", expand=True, fill="x", padx=(6, 0))

    def _handle(self, action: str) -> None:
        self.grab_release()
        self.destroy()
        self._on_action(self._reminder, action)
