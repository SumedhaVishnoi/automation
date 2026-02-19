@echo off
echo.
echo  ASIN Intelligence Hub - Starting Server
echo  =========================================
echo.
if exist ".venv\Scripts\activate.bat" ( call .venv\Scripts\activate.bat )
echo  Open your browser at: http://localhost:5000
echo  Press Ctrl+C to stop the server.
echo.
python app.py
pause
