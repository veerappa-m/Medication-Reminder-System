"""
UI Theme, palette constants, Treeview styling, and reusable Card widgets.
"""

import tkinter as tk
from tkinter import ttk
import customtkinter as ctk


PALETTE = {
    "bg_canvas": "#F4F7FA",
    "bg_card": "#FFFFFF",
    "bg_sidebar": "#0F172A",
    "bg_sidebar_hover": "#1E293B",
    "primary": "#0D9488",
    "primary_hover": "#0F766E",
    "primary_soft": "#CCFBF1",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "border": "#E2E8F0",
    "success": "#16A34A",
    "success_soft": "#DCFCE7",
    "warning": "#D97706",
    "warning_soft": "#FEF3C7",
    "danger": "#DC2626",
    "danger_soft": "#FEE2E2",
    "neutral": "#64748B",
    "neutral_soft": "#F1F5F9",
}


def configure_treeview_style() -> None:
    """Configure clean modern light-mode ttk.Treeview styling."""
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Med.Treeview",
        background="#FFFFFF",
        foreground=PALETTE["text_primary"],
        fieldbackground="#FFFFFF",
        rowheight=32,
        borderwidth=0,
        font=("Segoe UI", 10),
    )
    style.configure(
        "Med.Treeview.Heading",
        background="#F1F5F9",
        foreground=PALETTE["text_primary"],
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padding=(8, 6),
    )
    style.map(
        "Med.Treeview",
        background=[("selected", "#CCFBF1")],
        foreground=[("selected", "#0F172A")],
    )


class StatCard(ctk.CTkFrame):
    """Reusable KPI metric card for the Dashboard."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        title: str,
        value: str = "0",
        accent_color: str = PALETTE["primary"],
        bg_tint: str = "#FFFFFF",
    ) -> None:
        super().__init__(
            master,
            fg_color=bg_tint,
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
            height=78,
        )
        self.pack_propagate(False)
        self._bar = ctk.CTkFrame(self, width=5, fg_color=accent_color, corner_radius=4)
        self._bar.pack(side="left", fill="y", padx=(10, 8), pady=8)

        text_box = ctk.CTkFrame(self, fg_color="transparent")
        text_box.pack(side="left", fill="both", expand=True, padx=(2, 10), pady=8)

        self._title_lbl = ctk.CTkLabel(
            text_box,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        )
        self._title_lbl.pack(fill="x")

        self._value_lbl = ctk.CTkLabel(
            text_box,
            text=value,
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color=PALETTE["text_primary"],
            anchor="w",
        )
        self._value_lbl.pack(fill="x", pady=(1, 0))

    def set_value(self, value: str | int) -> None:
        self._value_lbl.configure(text=str(value))
