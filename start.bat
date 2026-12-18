@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Jarvis Phase 1

where python >nul 2>nul
if %errorlevel%==0 (
    python jarvis.py
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 jarvis.py
    goto :end
)

echo.
echo Python paoa jayni. Age python.org theke Python install koro,
echo install er somoy "Add python.exe to PATH" tick diye nio.
echo Tarpor ei start.bat abar double-click koro.
echo.

:end
pause
