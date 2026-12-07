"""
Application Entry Point for:
Take Your Meds - Smart Medication Reminder and Tracking System
"""

import os
import sys
import tempfile

# Ensure Matplotlib uses a writable config directory across locked-down environments
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "mpl_take_your_meds"))

from src.gui import TakeYourMedsApp


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    db_path = os.path.join(base_dir, "data", "take_your_meds.db")
    app = TakeYourMedsApp(db_path=db_path)
    app.mainloop()


if __name__ == "__main__":
    sys.exit(main())
