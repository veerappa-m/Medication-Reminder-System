# Take Your Meds – Smart Medication Reminder and Tracking System

A modular Python desktop application built with **CustomTkinter**, **SQLite**, **Matplotlib**, and **datetime** demonstrating **Object-Oriented, Procedural, Functional, Event-Driven, and Declarative** programming paradigms.

## Project Structure

```text
take_your_meds/
├── app.py                        # Application entry point
├── requirements.txt              # Python dependencies
├── README.md                     # Setup & architecture guide
├── data/                         # SQLite database storage (auto-created)
├── src/
│   ├── __init__.py
│   ├── models/                   # OOP Domain Entities (Abstraction, Inheritance, Encapsulation, Polymorphism)
│   │   ├── base.py               # BaseEntity (ABC), Person
│   │   ├── user.py               # User(Person) with PBKDF2-HMAC-SHA256 password hashing
│   │   ├── course.py             # MedicationCourse
│   │   ├── medicine.py           # Medicine
│   │   ├── reminder.py           # Reminder (Pending, Taken, Skipped, Missed, Snoozed)
│   │   └── history.py            # MedicationHistory
│   ├── dal/                      # Data Access Layer (Declarative SQLite queries)
│   │   └── database_manager.py   # DatabaseManager, schema, JOINs, aggregations
│   ├── bll/                      # Business Logic Layer (Procedural + Functional)
│   │   ├── validators.py         # Procedural input & domain validation
│   │   ├── procedures.py         # Course, Medicine, Schedule, Action, and Report procedures
│   │   └── functional_utils.py   # Pure functions, lambda, map(), filter(), sorted(), list comprehensions
│   ├── services/                 # Reminder Service Layer
│   │   └── reminder_service.py   # Due-dose & missed-dose evaluator + Test Reminder builder
│   └── gui/                      # Presentation Layer (Event-Driven CustomTkinter + Matplotlib)
│       ├── theme.py              # Palette, Treeview theme, StatCard widget
│       ├── login_view.py         # Sign In / Registration screen
│       ├── main_window.py        # Sidebar navigation, polling loop, event routing
│       ├── dashboard_view.py     # 6 KPI cards + Today's schedule table
│       ├── courses_view.py       # Course CRUD + Active/Completed filtering
│       ├── medicines_view.py     # Medicine CRUD + schedule generation
│       ├── reminders_view.py     # Smart Reminder Queue + Missed alerts
│       ├── reminder_popup.py     # Modal popup (Taken, Snooze 10m, Skip)
│       ├── history_view.py       # Search, Date/Status filters, CSV export
│       └── analytics_view.py     # Matplotlib Pie & Bar charts + Daily/Weekly reports
└── tests/
    └── test_take_your_meds.py    # 17 automated unit & integration test cases
```

## Installation & Setup

1. Ensure Python 3.10+ (tested on Python 3.15.2) with Tkinter support is installed.
2. Create and activate a virtual environment (or use the included `.venv`):
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

## Running the Application

### Option 1: Web Application (Browser UI at `http://127.0.0.1:5000`)
```powershell
python web_app.py
```
Or double-click `launch_web.bat`.

### Option 2: Desktop Application (CustomTkinter GUI)
```powershell
python app.py
```
Or double-click `launch_desktop.bat`.

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
