@echo off
setlocal enabledelayedexpansion
title Snoopy Chat - First-Time Setup
cd /d "%~dp0"

:: ============================================================
:: Snoopy Chat - First-Time Setup
:: Run AFTER start.bat has MongoDB, Neo4j, and Ollama running.
:: Creates admin account, verifies connections, seeds skills.
:: ============================================================

set "ROOT=%~dp0"
set "PYTHON=python"

:: Load Python path from runtime/paths.json
if exist "%ROOT%runtime\paths.json" (
    powershell -NoProfile -Command "$j = Get-Content -Raw '%ROOT%runtime\paths.json' | ConvertFrom-Json; $j.PSObject.Properties | ForEach-Object { $_.Name + '=' + $_.Value }" > "%TEMP%\snoopy_env.txt"
    for /f "usebackq tokens=1,* delims==" %%a in ("%TEMP%\snoopy_env.txt") do (
        if "%%a"=="python" set "PYTHON=%%b"
    )
    del "%TEMP%\snoopy_env.txt" >nul 2>&1
)

:: Try conda / venv
if exist "%ROOT%.venv\Scripts\activate.bat" (
    call "%ROOT%.venv\Scripts\activate.bat"
) else (
    where conda >nul 2>&1
    if !errorlevel! equ 0 (
        call conda activate snoopychat 2>nul
    )
)

echo.
echo   Make sure start.bat is running in another window first!
echo.

"%PYTHON%" scripts/first_time_setup.py

echo.
pause
