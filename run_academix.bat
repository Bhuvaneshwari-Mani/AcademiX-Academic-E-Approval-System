@echo off
title AcademiX - Academic E-Approval System
cd /d "%~dp0"
echo ========================================================
echo   Starting AcademiX - Academic E-Approval System
echo   Open your browser and visit: http://127.0.0.1:8000/
echo ========================================================
echo.
python manage.py runserver 127.0.0.1:8000
pause
