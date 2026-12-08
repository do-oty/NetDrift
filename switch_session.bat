@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo   NetDrift - Read-Only Session Launcher
echo ============================================
echo   [A] Alcatel-Lucent AOS (OmniSwitch)
echo   [C] Cisco IOS
echo   [O] Alcatel OmniStack (LS 6224 / 6200)
echo.

choice /c ACO /n /m "Select switch OS [A/C/O]: "
if errorlevel 3 goto :omnistack
if errorlevel 2 goto :cisco
if errorlevel 1 goto :alcatel

:alcatel
(echo no more&echo show running-directory&echo show configuration snapshot)| clip
set "OS_LABEL=Alcatel-Lucent AOS"
goto :launch

:cisco
(echo terminal length 0&echo show running-config)| clip
set "OS_LABEL=Cisco IOS"
goto :launch

:omnistack
(echo terminal datadump&echo show running-config)| clip
set "OS_LABEL=Alcatel OmniStack"
goto :launch

:launch
echo.
echo [+] Copied %OS_LABEL% read-only dump commands to clipboard.
echo     Right-click inside PuTTY to paste them before exiting.
echo.

if exist "latest.log" (
    del /f /q "latest.log"
)

if not exist "putty.exe" (
    echo [!] ERROR: putty.exe not found in "%~dp0".
    echo     Place portable putty.exe in this folder and try again.
    pause
    exit /b 1
)

echo [*] Launching PuTTY (logging to latest.log)...
"putty.exe" -sessionlog latest.log

if not exist "latest.log" (
    echo.
    echo [!] No latest.log was created. Did you cancel PuTTY before connecting?
    pause
    exit /b 1
)

echo.
echo [*] PuTTY closed. Running post-session audit...
if exist "%~dp0python\python.exe" (
    "%~dp0python\python.exe" "%~dp0audit.py" "%~dp0latest.log"
) else (
    where python >nul 2>&1
    if %errorlevel% equ 0 (
        python "%~dp0audit.py" "%~dp0latest.log"
    ) else (
        where py >nul 2>&1
        if %errorlevel% equ 0 (
            py -3 "%~dp0audit.py" "%~dp0latest.log"
        ) else (
            echo [!] Python not found. Place portable Python in "%~dp0python\" or install Python.
        )
    )
)

echo.
pause
