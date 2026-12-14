@echo off
rem Robin (Windows port) - one-time setup.
rem Creates a virtual environment and installs Robin's Python packages.
rem When called from run-windows.bat, ROBIN_NO_PAUSE is set so this
rem script does not pause as well (run-windows handles pausing).
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo ERROR: Python was not found.
        echo Install Python 3.10 or newer from https://www.python.org/downloads/
        echo and tick "Add python.exe to PATH" during setup, then run this again.
        if not defined ROBIN_NO_PAUSE pause
        exit /b 1
    )
    set "PY=python"
)

%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo ERROR: Robin needs Python 3.10 or newer. Your version:
    %PY% --version
    if not defined ROBIN_NO_PAUSE pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment in .venv ...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo ERROR: could not create the virtual environment.
        if not defined ROBIN_NO_PAUSE pause
        exit /b 1
    )
)

echo Installing Robin's packages (this can take a few minutes)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERROR: package installation failed. Check your internet connection
    echo and run setup-windows.bat again.
    if not defined ROBIN_NO_PAUSE pause
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo Created .env - open it and add one API key, or use Ollama locally.
)

if not exist "tor\tor.exe" (
    where tor >nul 2>nul
    if errorlevel 1 (
        echo.
        echo NOTE: tor.exe was not found yet. Robin needs Tor to search.
        echo Download the Tor Expert Bundle from
        echo   https://www.torproject.org/download/tor/
        echo and extract it so tor.exe is at:  %~dp0tor\tor.exe
        echo ^(Installing Tor Browser also works - Robin finds it.^)
    )
)

echo.
echo Setup complete. Start Robin with run-windows.bat
if not defined ROBIN_NO_PAUSE pause
endlocal
