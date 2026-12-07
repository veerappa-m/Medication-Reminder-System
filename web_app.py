"""
Web Application Entry Point for:
Take Your Meds - Smart Medication Reminder and Tracking System
Serves the browser interface at http://127.0.0.1:5000
"""

import os
import sys
import tempfile

os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_take_your_meds"))

from src.web import create_app


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(base_dir, "data", "take_your_meds.db")
    app = create_app(db_path=db_path)
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)


if __name__ == "__main__":
    sys.exit(main())
