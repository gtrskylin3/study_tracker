@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
    python -3 -m venv .venv || python -m venv .venv || goto fail
)

.venv\Scripts\python.exe -c "from PyQt6.QtWidgets import QApplication" 2>nul || (
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
)

start "" ".venv\Scripts\pythonw.exe" "main.py"
exit /b 0

:fail
echo Install Python 3.12 x64 and check your Internet connection.
pause
exit /b 1