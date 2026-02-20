@echo off
setlocal

cd /d "%~dp0"

if not exist .venv (
  echo Creating virtual environment...
  py -m venv .venv
  if errorlevel 1 (
    echo Failed to create venv. Make sure Python is installed.
    pause
    exit /b 1
  )
)

echo Activating virtual environment...
call .venv\Scripts\activate.bat
if errorlevel 1 (
  echo Failed to activate virtual environment.
  pause
  exit /b 1
)

echo Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
  echo Failed to install dependencies.
  pause
  exit /b 1
)

echo Starting app on http://localhost:5000 ...
python app.py

endlocal
