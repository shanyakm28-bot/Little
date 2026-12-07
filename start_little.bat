@echo off
rem Runs Little with a console window so you can see what it hears and says (for testing).
cd /d "%~dp0"
call venv\Scripts\activate
python src\main.py --console
echo.
echo Little stopped. Press any key to close.
pause
