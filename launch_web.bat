@echo off
cd /d "%~dp0"
echo Starting Take Your Meds Web Server at http://127.0.0.1:5000 ...
start "" http://127.0.0.1:5000
".venv\Scripts\python.exe" web_app.py
pause
