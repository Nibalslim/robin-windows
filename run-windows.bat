@echo off
rem Robin (Windows port) - start Tor and the web UI.
rem Pass --mcp to run the MCP server instead:  run-windows.bat --mcp
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

if not exist ".venv\Scripts\python.exe" (
    echo Robin is not set up yet - running setup-windows.bat first...
    rem ROBIN_NO_PAUSE stops setup pausing too - one pause is enough.
    set ROBIN_NO_PAUSE=1
    call setup-windows.bat
    if errorlevel 1 (
        echo.
        echo ERROR: setup failed - see the messages above, fix the
        echo problem, then run run-windows.bat again.
        pause
        exit /b 1
    )
    if not exist ".venv\Scripts\python.exe" exit /b 1
)

".venv\Scripts\python.exe" robin_windows.py %*
if errorlevel 1 pause
endlocal
