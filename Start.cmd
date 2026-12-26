@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" studio.py
) else (
  py -3 studio.py
)
if errorlevel 1 pause
