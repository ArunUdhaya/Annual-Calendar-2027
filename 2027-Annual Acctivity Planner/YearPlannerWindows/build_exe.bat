@echo off
cd /d "%~dp0"
python -m pip install --upgrade pip
python -m pip install pyinstaller winotify
pyinstaller --noconfirm --onefile --windowed --name YearPlanner year_planner.py
echo.
echo EXE created in dist folder if build completed successfully.
pause
