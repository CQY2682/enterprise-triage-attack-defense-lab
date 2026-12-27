@echo off
setlocal
title Enterprise Triage Attack-to-Defense Lab
cd /d "%~dp0"

set "PY_CMD="

:: 1. Try Python Launcher (py -3)
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto :run
)

:: 2. Try python on PATH (verifying it is real Python 3.10+, not the Store stub)
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto :run
)

:: 3. Try direct Windows Python 3.12 / standard user install paths
for %%P in (
    "C:\Users\user\AppData\Local\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
) do (
    if exist %%P (
        set "PY_CMD=%%P"
        goto :run
    )
)

echo [ERROR] Python 3.10+ was not found on this machine.
echo Please install Python 3 from https://www.python.org/downloads/ and try again.
echo.
pause
exit /b 1

:run
%PY_CMD% launch.py %*
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] The launcher exited with code %EXIT_CODE%. Review the message above.
    pause
    exit /b %EXIT_CODE%
)

endlocal
exit /b 0
