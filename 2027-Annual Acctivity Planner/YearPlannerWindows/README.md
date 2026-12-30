# Year Planner for Windows

A Windows desktop annual calendar and work scheduler, initially set to **2027** to match the supplied year-at-a-glance sample.

## Features
- 12-month annual calendar view (Sunday-first).
- Click a date to see its schedules.
- Add, edit and delete work, teaching, research, meeting, personal and deadline entries.
- Search all years by title, notes or category.
- Optional reminders (5, 10, 15, 30, 60 minutes or 1 day before).
- Always-on-top mode.
- SQLite database stored under `%APPDATA%\YearPlanner\year_planner.sqlite3`.
- JSON backup export/import.

## Requirements
- Windows 10 or Windows 11
- Python 3.10 or newer (select **Add Python to PATH** during installation)
- Tkinter (included with the standard Windows Python installer)

## Run from source
1. Extract this ZIP to a folder such as `Documents\YearPlanner`.
2. Open the extracted folder in File Explorer.
3. Double-click `run_year_planner.bat`.

Or open Command Prompt in the folder and run:
```bat
python year_planner.py
```

## Optional Windows toast notifications
Install the optional notification package:
```bat
python -m pip install -r requirements.txt
```
If `winotify` is installed, reminders use Windows toast notifications. Without it, the application displays an in-app message box when a reminder is due.

## Create a standalone EXE
1. Install Python 3.10+.
2. Run `build_exe.bat`.
3. The executable will be created at `dist\YearPlanner.exe`.

## Start automatically with Windows
After creating the EXE:
1. Press `Win + R`.
2. Enter `shell:startup` and press Enter.
3. Create a shortcut to `dist\YearPlanner.exe` in the Startup folder.

## Important reminder behaviour
- The app must be running for reminders to be checked.
- The computer must be awake and Windows must not be suppressing notifications.
- The app checks reminders every 15 seconds.
- A reminder is marked as delivered after it is triggered. Editing an event resets its reminder.
- Keep regular JSON backups, especially before moving to another PC.

## Data privacy
Schedules are stored locally on this Windows computer in SQLite. This starter application does not upload schedules to a cloud service or sync with Google Calendar.
