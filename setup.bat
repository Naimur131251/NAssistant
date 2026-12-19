@echo off
chcp 65001 >nul
cd /d "%~dp0"
title NAssistant Setup
echo ============================================================
echo  NAssistant Setup - ekbar chalalei hobe, abar chalaleo khoti nai
echo  (Safe to re-run. Nothing is overwritten.)
echo ============================================================
echo.
echo  Voy nai, age jene nao ki hobe / No fear, here is what happens:
echo   - Ei setup shudhu tomar PC-tei kaj korbe, kichu upload hobe na.
echo     (Everything stays on your PC. Nothing is uploaded, ever.)
echo   - Admin permission lagbe na. Kono account/API key lagbe na.
echo     (No admin rights, no account, no API key.)
echo   - Python check, config banano, voice package install ar
echo     Desktop e icon - eitukui. Tomar file delete/format hobe na.
echo   - Pochondo na hole folder delete korlei sob sesh.
echo     (Delete the folder anytime to remove everything.)
echo   - Bistaritio: SECURITY.md file ta pore nio.
echo.

rem ---- 1) Python ache kina ----
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo [X] Python paoa jayni / Python not found.
    echo     Age https://www.python.org theke Python 3.10+ install koro,
    echo     install er somoy "Add python.exe to PATH" tick diye nio.
    echo     Tarpor ei setup.bat abar double-click koro.
    echo.
    pause
    exit /b 1
)
echo [OK] Python paoa geche: %PY%
%PY% --version
echo.

rem ---- 2) config.json (na thakle example theke, thakle haat na) ----
if exist config.json (
    echo [OK] config.json age thekei ache, otay haat dilam na.
) else (
    copy /y config.example.json config.json >nul
    echo [OK] config.json baniye dilam config.example.json theke.
)
echo.

rem ---- 3) Voice er package (faster-whisper) ----
echo Voice command er package install hocche, ektu somoy lagte pare...
echo (Installing faster-whisper for voice commands...)
%PY% -m pip install --upgrade pip >nul 2>nul
%PY% -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo [!] Package install holo na. Internet ache kina dekho.
    echo     Typed command ekhn-o cholbe, voice pore abar try kora jabe:
    echo     %PY% -m pip install -r requirements.txt
    echo.
) else (
    echo [OK] Voice package install hoye geche.
)
echo.

rem ---- 4) Desktop e NAssistant icon ----
echo Desktop e NAssistant icon banacchi...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$pyw = (Get-Command pythonw -ErrorAction SilentlyContinue).Source;" ^
  "if (-not $pyw) { $pyw = (Get-Command python).Source };" ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$lnk = $ws.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'NAssistant.lnk'));" ^
  "$lnk.TargetPath = $pyw;" ^
  "$lnk.Arguments = '\"%~dp0jarvis.py\"';" ^
  "$lnk.WorkingDirectory = '%~dp0';" ^
  "$lnk.Description = 'NAssistant - tomar nijer PC assistant';" ^
  "$lnk.Save()"
if %errorlevel%==0 (
    echo [OK] Desktop e "NAssistant" icon toiri. Double-click korlei cholbe.
) else (
    echo [!] Desktop icon banano gelo na. start.bat double-click koreo cholbe.
)
echo.

rem ---- 5) Phone voice setup (icche hole) ----
set "PHONE="
set /p PHONE=Phone diye voice command dite chao? Setup wizard chalabo? [y/N] 
if /i "%PHONE%"=="y" (
    %PY% scripts\setup_wizard.py
) else (
    echo Thik ache, phone mode poreo kora jabe - setup.bat abar chalalei hobe.
)
echo.
echo ============================================================
echo  Setup shesh! Ebar Desktop er NAssistant icon e double-click koro,
echo  browser e http://127.0.0.1:8765 khulbe.
echo  Command er list dekhte NAssistant e 'help' lekho.
echo ============================================================
echo.
pause
