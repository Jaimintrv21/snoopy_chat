@echo off
setlocal enabledelayedexpansion
title Snoopy Chat - Worker Node
cd /d "%~dp0"

:: ============================================================
:: Snoopy Chat - Worker Node (Connector)
:: Run on a secondary PC to add its GPU/models to the main PC.
:: Starts Ollama locally and sends heartbeats to the main PC.
:: ============================================================

set "ROOT=%~dp0"
set "PYTHON=python"
set "OLLAMA=ollama"
set "OLLAMA_PORT=11436"
set "MAIN_PORT=8765"

:: Load paths from runtime/paths.json if available
if exist "%ROOT%runtime\paths.json" (
    powershell -NoProfile -Command "$j = Get-Content -Raw '%ROOT%runtime\paths.json' | ConvertFrom-Json; $j.PSObject.Properties | ForEach-Object { $_.Name + '=' + $_.Value }" > "%TEMP%\snoopy_env.txt"
    for /f "usebackq tokens=1,* delims==" %%a in ("%TEMP%\snoopy_env.txt") do (
        if "%%a"=="python" set "PYTHON=%%b"
        if "%%a"=="ollama" set "OLLAMA=%%b"
        if "%%a"=="ollama_models" set "OLLAMA_MODELS=%%b"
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

:: Get main PC IP from argument or ask
set "MAIN_IP=%~1"
set "PAIRING_CODE=%~2"
set "WORKER_NAME=%~3"

if "%MAIN_IP%"=="" (
    echo.
    echo   Snoopy Chat Worker Node Setup
    echo   ==============================
    echo.
    set /p "MAIN_IP=  Main PC IP address: "
)

if "!MAIN_IP!"=="" (
    echo [Worker] ERROR: Main PC IP address is required.
    echo Usage: server.bat ^<main-pc-ip^> [pairing-code] [worker-name]
    pause
    exit /b 1
)

if "%PAIRING_CODE%"=="" (
    set /p "PAIRING_CODE=  Pairing code (from admin panel, or press Enter to skip): "
)

if "%WORKER_NAME%"=="" (
    set /p "WORKER_NAME=  Name for this PC (or press Enter for default): "
)

:: ---- Start Ollama ----
echo.
echo [Worker] Starting Ollama on port %OLLAMA_PORT%...
set "OLLAMA_HOST=127.0.0.1:%OLLAMA_PORT%"
set "OLLAMA_NO_CLOUD=1"
set "OLLAMA_MAX_LOADED_MODELS=2"

set "OLLAMA_RUNNING=0"
tasklist /fi "imagename eq ollama.exe" 2>nul | find /i "ollama.exe" >nul
if !errorlevel! equ 0 (
    echo [Worker] Ollama already running
    set "OLLAMA_RUNNING=1"
)

if !OLLAMA_RUNNING! equ 0 (
    start "Ollama Worker" /min "%OLLAMA%" serve
    echo [Worker] Waiting for Ollama...
    set "TRIES=0"
    :ollama_wait
    timeout /t 1 /nobreak >nul
    curl -s http://127.0.0.1:!OLLAMA_PORT!/api/tags >nul 2>&1
    if !errorlevel! neq 0 (
        set /a TRIES+=1
        if !TRIES! lss 20 goto :ollama_wait
        echo [Worker] WARNING: Ollama did not start.
    ) else (
        echo [Worker] Ollama ready
    )
)

:: ---- Start heartbeat client ----
echo [Worker] Connecting to main PC at !MAIN_IP!:%MAIN_PORT%...
echo [Worker] Press Ctrl+C to stop.
echo.

set "ARGS=--main-ip !MAIN_IP! --main-port %MAIN_PORT% --ollama-port %OLLAMA_PORT%"
if not "!PAIRING_CODE!"=="" set "ARGS=!ARGS! --code !PAIRING_CODE!"
if not "!WORKER_NAME!"=="" set "ARGS=!ARGS! --name "!WORKER_NAME!""

"%PYTHON%" scripts/worker_heartbeat.py !ARGS!

echo.
echo [Worker] Stopped.
pause
