"""
Web Presentation Layer (Flask Routes).
Reuses the exact same OOP Models, DAL (DatabaseManager), BLL (procedures/functional_utils),
and ReminderService as the CustomTkinter desktop GUI.
"""

from datetime import date, datetime, timedelta
import io
import os
import secrets
from functools import wraps
from typing import Any, Callable, Optional

from flask import (
    Flask,
    Response,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from src.bll import (
    ValidationError,
    add_course,
    add_medicine,
    authenticate_user,
    calculate_user_statistics,
    delete_course_record,
    delete_medicine_record,
    export_history_to_csv,
    filter_courses_by_status,
    filter_history_records,
    filter_reminders_by_status,
    generate_daily_report,
    generate_weekly_report,
    record_medication_action,
    register_user,
    sort_schedules_chronologically,
    update_course_record,
    update_medicine_record,
)
from src.bll.validators import validate_date_str
from src.dal import DatabaseError, DatabaseManager, DuplicateRecordError
from src.models import User
from src.services import ReminderService


def create_app(db_path: str = "data/take_your_meds.db") -> Flask:
    """Flask application factory sharing a single DatabaseManager and ReminderService."""
    template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
    app = Flask(__name__, template_folder=template_dir)
    app.secret_key = os.environ.get("TAKE_YOUR_MEDS_SECRET", secrets.token_hex(32))

    db = DatabaseManager(db_path=db_path)
    reminder_service = ReminderService(db, missed_grace_minutes=30)
    app.config["DB_MANAGER"] = db
    app.config["REMINDER_SERVICE"] = reminder_service

    @app.before_request
    def load_current_user() -> None:
        uid = session.get("user_id")
        g.user = db.get_user_by_id(uid) if uid else None

    def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if g.user is None:
                return redirect(url_for("login"))
            return fn(*args, **kwargs)

        return wrapper

    @app.route("/")
    def index() -> Any:
        if g.user is not None:
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login() -> Any:
        if g.user is not None:
            return redirect(url_for("dashboard"))
        mode = request.args.get("mode", "login")
        if request.method == "POST":
            action = request.form.get("form_mode", "login")
            username = request.form.get("username", "")
            password = request.form.get("password", "")
            try:
                if action == "register":
                    full_name = request.form.get("full_name", "")
                    email = request.form.get("email", "")
                    register_user(db, username=username, full_name=full_name, password=password, email=email)
                    flash("Account created successfully! Please sign in.", "success")
                    return redirect(url_for("login", mode="login"))
                user: User = authenticate_user(db, username=username, password=password)
                session["user_id"] = user.id
                reminder_service.reset_session_notifications()
                return redirect(url_for("dashboard"))
            except (ValidationError, DuplicateRecordError, DatabaseError) as exc:
                flash(str(exc), "danger")
                mode = action
        return render_template("login.html", mode=mode)

    @app.route("/logout")
    def logout() -> Any:
        session.clear()
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard() -> Any:
        today_str = date.today().strftime("%Y-%m-%d")
        reminder_service.evaluate_user_reminders(g.user.id)
        stats = calculate_user_statistics(db, g.user.id, today_str)
        schedules = sort_schedules_chronologically(
            db.get_schedules_by_user(g.user.id, target_date=today_str)
        )
        return render_template(
            "dashboard.html",
            active_page="dashboard",
            stats=stats,
            schedules=schedules,
            today_pretty=datetime.now().strftime("%A, %d %B %Y"),
        )

    @app.route("/courses", methods=["GET", "POST"])
    @login_required
    def courses() -> Any:
        if request.method == "POST":
            op = request.form.get("op", "save")
            try:
                if op == "delete":
                    course_id = int(request.form["course_id"])
                    delete_course_record(db, g.user.id, course_id)
                    flash("Medication course deleted.", "success")
                else:
                    course_id_raw = request.form.get("course_id", "").strip()
                    name = request.form.get("course_name", "")
                    start = request.form.get("start_date", "")
                    duration = request.form.get("duration_days", "")
                    desc = request.form.get("description", "")
                    status = request.form.get("status", "Active")
                    if course_id_raw:
                        update_course_record(
                            db,
                            g.user.id,
                            int(course_id_raw),
                            name,
                            start,
                            duration,
                            desc,
                            status=status,
                        )
                        flash("Medication course updated.", "success")
                    else:
                        add_course(db, g.user.id, name, start, duration, desc)
                        flash("Medication course created.", "success")
            except (ValidationError, DuplicateRecordError, DatabaseError, ValueError) as exc:
                flash(str(exc), "danger")
            return redirect(url_for("courses", status=request.args.get("status", "All")))

        status_filter = request.args.get("status", "All")
        edit_id = request.args.get("edit")
        edit_course = db.get_course_by_id(int(edit_id)) if edit_id and edit_id.isdigit() else None
        if edit_course and edit_course.user_id != g.user.id:
            edit_course = None

        all_courses = db.get_courses_by_user(g.user.id)
        filtered_courses = filter_courses_by_status(all_courses, status_filter)
        return render_template(
            "courses.html",
            active_page="courses",
            courses=filtered_courses,
            status_filter=status_filter,
            edit_course=edit_course,
            today_str=date.today().strftime("%Y-%m-%d"),
        )

    @app.route("/medicines", methods=["GET", "POST"])
    @login_required
    def medicines() -> Any:
        if request.method == "POST":
            op = request.form.get("op", "save")
            try:
                if op == "delete":
                    med_id = int(request.form["medicine_id"])
                    delete_medicine_record(db, g.user.id, med_id)
                    flash("Medicine deleted.", "success")
                else:
                    med_id_raw = request.form.get("medicine_id", "").strip()
                    course_id = int(request.form.get("course_id", "0"))
                    med_name = request.form.get("medicine_name", "")
                    dosage = request.form.get("dosage", "")
                    freq = request.form.get("frequency", "")
                    timings = request.form.get("daily_timings", "")
                    instr = request.form.get("instructions", "")
                    if med_id_raw:
                        update_medicine_record(
                            db, g.user.id, int(med_id_raw), med_name, dosage, freq, timings, instr
                        )
                        flash("Medicine updated and future schedules refreshed.", "success")
                    else:
                        add_medicine(
                            db, g.user.id, course_id, med_name, dosage, freq, timings, instr
                        )
                        flash("Medicine added and schedules generated.", "success")
            except (ValidationError, DuplicateRecordError, DatabaseError, ValueError) as exc:
                flash(str(exc), "danger")
            return redirect(url_for("medicines"))

        user_courses = db.get_courses_by_user(g.user.id)
        user_meds = db.get_medicines_by_user(g.user.id)
        edit_id = request.args.get("edit")
        edit_med = db.get_medicine_by_id(int(edit_id)) if edit_id and edit_id.isdigit() else None
        return render_template(
            "medicines.html",
            active_page="medicines",
            courses=user_courses,
            medicines=user_meds,
            edit_med=edit_med,
        )

    @app.route("/reminders")
    @login_required
    def reminders() -> Any:
        reminder_service.evaluate_user_reminders(g.user.id)
        tab = request.args.get("tab", "pending")
        today_str = date.today().strftime("%Y-%m-%d")
        all_today = sort_schedules_chronologically(
            db.get_schedules_by_user(g.user.id, target_date=today_str)
        )
        all_missed = filter_reminders_by_status(db.get_schedules_by_user(g.user.id), ["Missed"])

        if tab == "all":
            rows = all_today
        elif tab == "missed":
            rows = all_missed
        else:
            rows = filter_reminders_by_status(all_today, ["Pending", "Snoozed"])

        return render_template(
            "reminders.html",
            active_page="reminders",
            tab=tab,
            reminders=rows,
            missed_list=list(reversed(all_missed[-5:])),
            total_missed=len(all_missed),
        )

    @app.route("/reminders/action", methods=["POST"])
    @login_required
    def reminder_action() -> Any:
        schedule_id_raw = request.form.get("schedule_id", "").strip()
        action = request.form.get("action", "")
        next_url = request.form.get("next") or request.referrer or url_for("dashboard")

        if not schedule_id_raw:
            flash(
                f"Test action '{action}' simulated! Add a medicine to record live schedule actions.",
                "info",
            )
            return redirect(next_url)

        try:
            sched_id = int(schedule_id_raw)
            record_medication_action(db, g.user.id, sched_id, action, snooze_minutes=10)
            reminder_service.clear_notification_for_schedule(sched_id)
            flash(
                f"Dose marked as {action}." + (" Snoozed for 10 minutes." if action == "Snoozed" else ""),
                "success",
            )
        except (ValidationError, DatabaseError, ValueError) as exc:
            flash(str(exc), "danger")
        return redirect(next_url)

    @app.route("/api/reminders/poll")
    @login_required
    def poll_reminders() -> Any:
        result = reminder_service.evaluate_user_reminders(g.user.id)
        return jsonify(
            {
                "due": [r.to_dict() for r in result["due"]],
                "newly_missed": [r.to_dict() for r in result["newly_missed"]],
            }
        )

    @app.route("/api/reminders/test")
    @login_required
    def test_reminder_api() -> Any:
        rem = reminder_service.build_test_reminder(g.user.id)
        return jsonify({"reminder": rem.to_dict(), "is_test": rem.id is None})

    @app.route("/history")
    @login_required
    def history() -> Any:
        search = request.args.get("search", "")
        status = request.args.get("status", "All")
        date_range = request.args.get("range", "all")
        specific_date = request.args.get("date", "").strip()

        start_date: Optional[str] = None
        end_date: Optional[str] = None
        exact_date: Optional[str] = None
        today = date.today()

        if date_range == "today":
            start_date = end_date = today.strftime("%Y-%m-%d")
        elif date_range == "week":
            start_date = (today - timedelta(days=6)).strftime("%Y-%m-%d")
            end_date = today.strftime("%Y-%m-%d")
        elif date_range == "specific" and specific_date:
            try:
                exact_date = validate_date_str(specific_date, "Filter Date")
                start_date = end_date = exact_date
            except ValidationError as exc:
                flash(str(exc), "danger")

        raw = db.get_history_by_user(g.user.id, start_date=start_date, end_date=end_date)
        records = filter_history_records(
            raw, search_text=search, status=status, target_date=exact_date
        )
        return render_template(
            "history.html",
            active_page="history",
            records=records,
            search=search,
            status=status,
            date_range=date_range,
            specific_date=specific_date,
        )

    @app.route("/history/export")
    @login_required
    def export_history() -> Any:
        records = db.get_history_by_user(g.user.id)
        buf = io.StringIO()
        import csv

        writer = csv.writer(buf)
        writer.writerow(
            ["History ID", "Medicine", "Dosage", "Action", "Action Time", "Scheduled Date", "Scheduled Time", "Notes"]
        )
        for rec in records:
            writer.writerow(
                [rec.id, rec.medicine_name, rec.dosage, rec.action, rec.action_time, rec.scheduled_date, rec.scheduled_time, rec.notes]
            )
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=medication_history.csv"},
        )

    @app.route("/analytics")
    @login_required
    def analytics() -> Any:
        today_str = date.today().strftime("%Y-%m-%d")
        stats = calculate_user_statistics(db, g.user.id, today_str)
        daily_report = generate_daily_report(db, g.user.id, today_str)
        weekly_report = generate_weekly_report(db, g.user.id, today_str)
        return render_template(
            "analytics.html",
            active_page="analytics",
            stats=stats,
            daily_report=daily_report,
            weekly_report=weekly_report,
        )

    @app.route("/analytics/pie.png")
    @login_required
    def analytics_pie_png() -> Any:
        stats = calculate_user_statistics(db, g.user.id, date.today().strftime("%Y-%m-%d"))
        fig = Figure(figsize=(5.0, 3.6), dpi=120, facecolor="#FFFFFF")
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
            ax.text(0.5, 0.5, "No scheduled doses\nin the last 7 days", ha="center", va="center", color="#64748B")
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
            )
        ax.set_title("7-Day Dose Status Distribution", fontsize=11, fontweight="bold")
        fig.tight_layout()
        buf = io.BytesIO()
        FigureCanvasAgg(fig).print_png(buf)
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    @app.route("/analytics/bar.png")
    @login_required
    def analytics_bar_png() -> Any:
        stats = calculate_user_statistics(db, g.user.id, date.today().strftime("%Y-%m-%d"))
        fig = Figure(figsize=(5.4, 3.6), dpi=120, facecolor="#FFFFFF")
        ax = fig.add_subplot(111)
        series = stats["weekly_series"]
        if not series:
            ax.text(0.5, 0.5, "Add a course & medicines\nto view daily adherence bars", ha="center", va="center", color="#64748B")
            ax.axis("off")
        else:
            dates = [row["scheduled_date"][5:] for row in series]
            x = list(range(len(dates)))
            w = 0.2
            ax.bar([i - 1.5 * w for i in x], [r["taken"] for r in series], width=w, label="Taken", color="#16A34A")
            ax.bar([i - 0.5 * w for i in x], [r["pending"] for r in series], width=w, label="Pending", color="#D97706")
            ax.bar([i + 0.5 * w for i in x], [r["skipped"] for r in series], width=w, label="Skipped", color="#64748B")
            ax.bar([i + 1.5 * w for i in x], [r["missed"] for r in series], width=w, label="Missed", color="#DC2626")
            ax.set_xticks(x)
            ax.set_xticklabels(dates, fontsize=9)
            ax.set_ylabel("Doses")
            ax.legend(fontsize=8, frameon=False, ncol=2)
            ax.grid(axis="y", linestyle="--", alpha=0.3)
        ax.set_title("Daily Medication Status (Last 7 Days)", fontsize=11, fontweight="bold")
        fig.tight_layout()
        buf = io.BytesIO()
        FigureCanvasAgg(fig).print_png(buf)
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    @app.route("/analytics/report.txt")
    @login_required
    def download_report_txt() -> Any:
        mode = request.args.get("mode", "weekly")
        today_str = date.today().strftime("%Y-%m-%d")
        content = (
            generate_daily_report(db, g.user.id, today_str)
            if mode == "daily"
            else generate_weekly_report(db, g.user.id, today_str)
        )
        return Response(
            content + "\n",
            mimetype="text/plain",
            headers={"Content-Disposition": f"attachment; filename=take_your_meds_{mode}_report.txt"},
        )

    return app
