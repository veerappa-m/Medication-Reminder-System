"""
Login and Registration View (Event-Driven Presentation Layer).
"""

from typing import Callable
import customtkinter as ctk

from src.bll import ValidationError, authenticate_user, register_user
from src.dal import DatabaseError, DatabaseManager, DuplicateRecordError
from src.gui.theme import PALETTE
from src.models import User


class LoginView(ctk.CTkFrame):
    """Centered authentication card supporting Sign In and User Registration."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        on_login_success: Callable[[User], None],
    ) -> None:
        super().__init__(master, fg_color=PALETTE["bg_canvas"])
        self._db = db
        self._on_login_success = on_login_success
        self._mode = "Login"

        self._build_ui()

    def _build_ui(self) -> None:
        container = ctk.CTkFrame(
            self,
            width=440,
            fg_color=PALETTE["bg_card"],
            corner_radius=16,
            border_width=1,
            border_color=PALETTE["border"],
        )
        container.place(relx=0.5, rely=0.5, anchor="center")

        header = ctk.CTkFrame(container, fg_color="transparent")
        header.pack(fill="x", padx=32, pady=(28, 12))

        ctk.CTkLabel(
            header,
            text="Take Your Meds",
            font=ctk.CTkFont(family="Segoe UI", size=26, weight="bold"),
            text_color=PALETTE["primary_hover"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            header,
            text="Smart Medication Reminder & Adherence Tracking",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        self._mode_switch = ctk.CTkSegmentedButton(
            container,
            values=["Login", "Register"],
            command=self._on_mode_change,
            fg_color="#E2E8F0",
            unselected_color="#E2E8F0",
            unselected_hover_color="#CBD5E1",
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            text_color=PALETTE["text_primary"],
            height=36,
        )
        self._mode_switch.set("Login")
        self._mode_switch.pack(fill="x", padx=32, pady=(6, 14))

        form = ctk.CTkFrame(container, fg_color="transparent")
        form.pack(fill="x", padx=32)

        ctk.CTkLabel(
            form,
            text="Username",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(fill="x")
        self._username_entry = ctk.CTkEntry(form, placeholder_text="Enter username", height=38)
        self._username_entry.pack(fill="x", pady=(4, 10))

        self._register_fields = ctk.CTkFrame(form, fg_color="transparent")

        ctk.CTkLabel(
            self._register_fields,
            text="Full Name",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(fill="x")
        self._fullname_entry = ctk.CTkEntry(
            self._register_fields, placeholder_text="e.g., Ananya Sharma", height=38
        )
        self._fullname_entry.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            self._register_fields,
            text="Email (optional)",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(fill="x")
        self._email_entry = ctk.CTkEntry(
            self._register_fields, placeholder_text="name@example.com", height=38
        )
        self._email_entry.pack(fill="x", pady=(4, 10))

        ctk.CTkLabel(
            form,
            text="Password",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=PALETTE["text_secondary"],
            anchor="w",
        ).pack(fill="x")
        self._password_entry = ctk.CTkEntry(
            form, placeholder_text="Enter password", show="*", height=38
        )
        self._password_entry.pack(fill="x", pady=(4, 12))
        self._password_entry.bind("<Return>", lambda _e: self._on_submit())

        self._feedback_lbl = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=PALETTE["danger"],
            wraplength=360,
        )
        self._feedback_lbl.pack(fill="x", padx=32, pady=(0, 6))

        self._submit_btn = ctk.CTkButton(
            container,
            text="Sign In",
            height=42,
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            command=self._on_submit,
        )
        self._submit_btn.pack(fill="x", padx=32, pady=(4, 26))

    def _on_mode_change(self, value: str) -> None:
        self._mode = value
        self._feedback_lbl.configure(text="", text_color=PALETTE["danger"])
        if value == "Register":
            self._register_fields.pack(fill="x", before=self._password_entry.master.winfo_children()[-2])
            self._submit_btn.configure(text="Create Account")
        else:
            self._register_fields.pack_forget()
            self._submit_btn.configure(text="Sign In")

    def _on_submit(self) -> None:
        username = self._username_entry.get()
        password = self._password_entry.get()
        try:
            if self._mode == "Login":
                user = authenticate_user(self._db, username=username, password=password)
                self._password_entry.delete(0, "end")
                self._feedback_lbl.configure(text="")
                self._on_login_success(user)
            else:
                full_name = self._fullname_entry.get()
                email = self._email_entry.get()
                register_user(
                    self._db,
                    username=username,
                    full_name=full_name,
                    password=password,
                    email=email,
                )
                self._feedback_lbl.configure(
                    text="Account created successfully! Switching to Sign In...",
                    text_color=PALETTE["success"],
                )
                self._password_entry.delete(0, "end")
                self._mode_switch.set("Login")
                self._on_mode_change("Login")
                self._feedback_lbl.configure(
                    text="Registration successful. Please sign in.",
                    text_color=PALETTE["success"],
                )
        except (ValidationError, DuplicateRecordError, DatabaseError) as exc:
            self._feedback_lbl.configure(text=str(exc), text_color=PALETTE["danger"])
