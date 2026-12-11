@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 chay_web.py
) else (
    python chay_web.py
)
if errorlevel 1 pause
