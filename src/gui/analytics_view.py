"""
Reports and Analytics View (Module 7).
Embeds Matplotlib Pie Chart and Bar Chart inside CustomTkinter,
computes adherence percentages, and generates Daily and Weekly reports.
"""

from datetime import date
from tkinter import filedialog, messagebox
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from src.bll import (
    calculate_user_statistics,
    generate_daily_report,
    generate_weekly_report,
)
from src.dal import DatabaseManager
from src.gui.theme import PALETTE, StatCard


class AnalyticsView(ctk.CTkFrame):
    """GUI view displaying Matplotlib adherence charts and daily/weekly reports."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        db: DatabaseManager,
        user_id: int,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self._db = db
        self._user_id = user_id
        self._canvas_pie: FigureCanvasTkAgg | None = None
        self._canvas_bar: FigureCanvasTkAgg | None = None

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            header,
            text="Reports & Adherence Analytics",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        btns = ctk.CTkFrame(header, fg_color="transparent")
        btns.pack(side="right")

        ctk.CTkButton(
            btns,
            text="Save Report (.txt)",
            fg_color=PALETTE["primary"],
            hover_color=PALETTE["primary_hover"],
            command=self._save_report,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns,
            text="Refresh Charts",
            fg_color=PALETTE["neutral"],
            hover_color="#475569",
            command=self.refresh,
        ).pack(side="left")

        # KPI Strip
        kpi_row = ctk.CTkFrame(self, fg_color="transparent")
        kpi_row.pack(fill="x", pady=(0, 12))
        for col in range(3):
            kpi_row.columnconfigure(col, weight=1, uniform="akpi")

        self._card_today_adh = StatCard(kpi_row, "Today's Adherence", "0.0%", PALETTE["success"])
        self._card_week_adh = StatCard(kpi_row, "7-Day Weekly Adherence", "0.0%", PALETTE["primary"])
        self._card_week_doses = StatCard(kpi_row, "Doses Tracked (7 Days)", "0", "#0284C7")

        self._card_today_adh.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self._card_week_adh.grid(row=0, column=1, sticky="nsew", padx=6)
        self._card_week_doses.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        # Charts Row
        charts_row = ctk.CTkFrame(self, fg_color="transparent")
        charts_row.pack(fill="both", expand=True, pady=(0, 12))
        charts_row.columnconfigure(0, weight=1, uniform="chart")
        charts_row.columnconfigure(1, weight=1, uniform="chart")
        charts_row.rowconfigure(0, weight=1)

        self._pie_container = ctk.CTkFrame(
            charts_row,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        self._pie_container.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self._bar_container = ctk.CTkFrame(
            charts_row,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
        )
        self._bar_container.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        # Text Report Preview Card
        report_card = ctk.CTkFrame(
            self,
            fg_color=PALETTE["bg_card"],
            corner_radius=12,
            border_width=1,
            border_color=PALETTE["border"],
            height=190,
        )
        report_card.pack(fill="x")
        report_card.pack_propagate(False)

        rpt_top = ctk.CTkFrame(report_card, fg_color="transparent")
        rpt_top.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            rpt_top,
            text="Generated Summary Report",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=PALETTE["text_primary"],
        ).pack(side="left")

        self._report_mode = ctk.CTkSegmentedButton(
            rpt_top,
            values=["Daily Report", "Weekly Report"],
            command=lambda _v: self._update_report_text(),
            fg_color="#E2E8F0",
            unselected_color="#E2E8F0",
            unselected_hover_color="#CBD5E1",
            selected_color=PALETTE["primary"],
            selected_hover_color=PALETTE["primary_hover"],
            text_color=PALETTE["text_primary"],
        )
        self._report_mode.set("Weekly Report")
        self._report_mode.pack(side="right")

        self._report_box = ctk.CTkTextbox(
            report_card,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#F8FAFC",
            text_color=PALETTE["text_primary"],
        )
        self._report_box.pack(fill="both", expand=True, padx=14, pady=(0, 12))

    def _render_pie_chart(self, stats: dict) -> None:
        for child in self._pie_container.winfo_children():
            child.destroy()

        fig = Figure(figsize=(4.4, 3.2), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)

        values = [
            stats["weekly_taken"],
            stats["weekly_pending"],
            stats["weekly_skipped"],
            stats["weekly_missed"],
        ]
        labels = ["Taken", "Pending", "Skipped", "Missed"]
        colors = ["#16A34A", "#D97706", "#64748B", "#DC2626"]

        non_zero = [(v, l, c) for v, l, c in zip(values, labels, colors) if v > 0]
        if not non_zero:
            ax.text(
                0.5,
                0.5,
                "No scheduled doses\nin the last 7 days",
                ha="center",
                va="center",
                fontsize=11,
                color="#64748B",
            )
            ax.axis("off")
        else:
            vals, lbls, cols = zip(*non_zero)
            ax.pie(
                vals,
                labels=lbls,
                colors=cols,
                autopct="%1.1f%%",
                startangle=90,
                wedgeprops={"edgecolor": "#FFFFFF", "linewidth": 1.5},
                textprops={"fontsize": 9},
            )
        ax.set_title("7-Day Dose Status Distribution", fontsize=11, fontweight="bold", pad=10)
        fig.tight_layout()

        self._canvas_pie = FigureCanvasTkAgg(fig, master=self._pie_container)
        self._canvas_pie.draw()
        self._canvas_pie.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)

    def _render_bar_chart(self, stats: dict) -> None:
        for child in self._bar_container.winfo_children():
            child.destroy()

        fig = Figure(figsize=(4.8, 3.2), dpi=100, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)

        series = stats["weekly_series"]
        if not series:
            ax.text(
                0.5,
                0.5,
                "Add a medication course & medicines\nto view daily adherence bars",
                ha="center",
                va="center",
                fontsize=10,
                color="#64748B",
            )
            ax.axis("off")
        else:
            dates = [row["scheduled_date"][5:] for row in series]
            taken = [row["taken"] for row in series]
            skipped = [row["skipped"] for row in series]
            missed = [row["missed"] for row in series]
            pending = [row["pending"] for row in series]

            x = list(range(len(dates)))
            width = 0.2
            ax.bar([i - 1.5 * width for i in x], taken, width=width, label="Taken", color="#16A34A")
            ax.bar([i - 0.5 * width for i in x], pending, width=width, label="Pending", color="#D97706")
            ax.bar([i + 0.5 * width for i in x], skipped, width=width, label="Skipped", color="#64748B")
            ax.bar([i + 1.5 * width for i in x], missed, width=width, label="Missed", color="#DC2626")

            ax.set_xticks(x)
            ax.set_xticklabels(dates, fontsize=8)
            ax.set_ylabel("Doses", fontsize=9)
            ax.legend(fontsize=8, frameon=False, ncol=2)
            ax.grid(axis="y", linestyle="--", alpha=0.3)

        ax.set_title("Daily Medication Status (Last 7 Days)", fontsize=11, fontweight="bold", pad=10)
        fig.tight_layout()

        self._canvas_bar = FigureCanvasTkAgg(fig, master=self._bar_container)
        self._canvas_bar.draw()
        self._canvas_bar.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)

    def _update_report_text(self) -> None:
        today_str = date.today().strftime("%Y-%m-%d")
        if self._report_mode.get() == "Daily Report":
            report = generate_daily_report(self._db, self._user_id, today_str)
        else:
            report = generate_weekly_report(self._db, self._user_id, today_str)

        self._report_box.configure(state="normal")
        self._report_box.delete("1.0", "end")
        self._report_box.insert("1.0", report)
        self._report_box.configure(state="disabled")

    def _save_report(self) -> None:
        mode = self._report_mode.get().lower().replace(" ", "_")
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile=f"take_your_meds_{mode}.txt",
        )
        if not file_path:
            return
        content = self._report_box.get("1.0", "end").strip()
        with open(file_path, "w", encoding="utf-8") as fh:
            fh.write(content + "\n")
        messagebox.showinfo("Saved", f"Report saved to {file_path}")

    def refresh(self) -> None:
        today_str = date.today().strftime("%Y-%m-%d")
        stats = calculate_user_statistics(self._db, self._user_id, today_str)
        self._card_today_adh.set_value(f"{stats['today_adherence']:.1f}%")
        self._card_week_adh.set_value(f"{stats['weekly_adherence']:.1f}%")
        self._card_week_doses.set_value(stats["weekly_total"])

        self._render_pie_chart(stats)
        self._render_bar_chart(stats)
        self._update_report_text()
