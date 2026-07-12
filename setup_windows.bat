@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found.
  echo Install Python 3.10, 3.11, or 3.12 and select "Add Python to PATH".
  pause
  exit /b 1
)

py -3 -m venv .venv
if errorlevel 1 goto :error

call .venv\Scripts\activate
python -m pip install --upgrade pip wheel setuptools
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Full YOLO installation failed. Installing lightweight fallback dependencies...
  python -m pip install -r requirements-fallback.txt
)

echo.
echo Setup complete. Run run_windows.bat
pause
exit /b 0

:error
echo Setup failed.
pause
exit /b 1
