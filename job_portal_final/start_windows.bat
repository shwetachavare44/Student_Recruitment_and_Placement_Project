@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First complete setup steps in README.md.
  pause
  exit /b 1
)
if not exist ".env" (
  echo Run configure.py first and set MySQL credentials.
  pause
  exit /b 1
)
.venv\Scripts\python.exe app.py
pause
