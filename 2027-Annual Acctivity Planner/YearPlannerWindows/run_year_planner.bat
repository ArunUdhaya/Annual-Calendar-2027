@echo off
cd /d "%~dp0"
python year_planner.py
if errorlevel 1 pause
