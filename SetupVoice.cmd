@echo off
cd /d "%~dp0"
echo This optional setup downloads Windows voice and camera packages from PyPI
echo and the multilingual Whisper base speech model from Hugging Face.
echo Close the window to cancel before downloading.
pause
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" prepare_voice.py || goto fail
echo Done. Open Start.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check Python 3.12 x64 and your internet connection.
pause
exit /b 1
