@echo off
echo.
echo  ASIN Intelligence Hub - Setup
echo  ==============================
echo.
python --version >nul 2>&1
if errorlevel 1 ( echo ERROR: Python not found. Install from python.org & pause & exit /b 1 )
echo [1/3] Creating virtual environment...
python -m venv .venv
echo [2/3] Activating...
call .venv\Scripts\activate.bat
echo [3/3] Installing packages...
pip install -r requirements.txt
echo.
echo  Done! Run start.bat to launch the server.
echo.
pause
