@echo off
setlocal enabledelayedexpansion
title Snoopy Chat - Starting...
cd /d "%~dp0"

:: ============================================================
:: Snoopy Chat - Start Script
:: Starts MongoDB, Neo4j, Ollama, and the backend server.
:: Works with or without a conda environment.
:: ============================================================

set "ROOT=%~dp0"
set "LOGS=%ROOT%logs"
set "DATA=%ROOT%data"

if not exist "%LOGS%" mkdir "%LOGS%"
if not exist "%DATA%\mongo" mkdir "%DATA%\mongo"

:: Load paths from runtime/paths.json if available
set "PYTHON=python"
set "NODE=node"
set "MONGOD=mongod"
set "NEO4J="
set "JAVA_HOME="
set "OLLAMA=ollama"
set "OLLAMA_MODELS="

if exist "%ROOT%runtime\paths.json" (
    for /f "usebackq tokens=1,2 delims=:," %%a in ("%ROOT%runtime\paths.json") do (
        set "KEY=%%~a"
        set "VAL=%%~b"
        set "KEY=!KEY: =!"
        set "VAL=!VAL: =!"
        set "KEY=!KEY:"=!"
        set "VAL=!VAL:"=!"
        if "!KEY!"=="python" set "PYTHON=!VAL!"
        if "!KEY!"=="node" set "NODE=!VAL!"
        if "!KEY!"=="mongod" set "MONGOD=!VAL!"
        if "!KEY!"=="neo4j" set "NEO4J=!VAL!"
        if "!KEY!"=="java_home" set "JAVA_HOME=!VAL!"
        if "!KEY!"=="ollama" set "OLLAMA=!VAL!"
        if "!KEY!"=="ollama_models" set "OLLAMA_MODELS=!VAL!"
    )
)

:: Try conda environment
if exist "%ROOT%.venv\Scripts\activate.bat" (
    call "%ROOT%.venv\Scripts\activate.bat"
    echo [Snoopy] Using .venv environment
) else (
    where conda >nul 2>&1
    if !errorlevel! equ 0 (
        call conda activate snoopychat 2>nul
        if !errorlevel! equ 0 (
            echo [Snoopy] Using conda snoopychat environment
        )
    )
)

:: ---- MongoDB ----
echo [Snoopy] Starting MongoDB...
set "MONGO_RUNNING=0"
tasklist /fi "imagename eq mongod.exe" 2>nul | find /i "mongod.exe" >nul
if !errorlevel! equ 0 (
    echo [Snoopy] MongoDB already running
    set "MONGO_RUNNING=1"
)

if !MONGO_RUNNING! equ 0 (
    start "MongoDB" /min "%MONGOD%" --dbpath "%DATA%\mongo" --bind_ip 127.0.0.1 --port 27017 --logpath "%LOGS%\mongod.log" --logappend
    echo [Snoopy] Waiting for MongoDB...
    set "TRIES=0"
    :mongo_wait
    timeout /t 1 /nobreak >nul
    "%MONGOD%" --eval "db.adminCommand('ping')" --quiet >nul 2>&1
    if !errorlevel! neq 0 (
        set /a TRIES+=1
        if !TRIES! lss 15 goto :mongo_wait
        echo [Snoopy] WARNING: MongoDB did not start. Check %LOGS%\mongod.log
    ) else (
        echo [Snoopy] MongoDB ready
    )
)

:: ---- Ollama ----
echo [Snoopy] Starting Ollama...
set "OLLAMA_RUNNING=0"
tasklist /fi "imagename eq ollama.exe" 2>nul | find /i "ollama.exe" >nul
if !errorlevel! equ 0 (
    echo [Snoopy] Ollama already running
    set "OLLAMA_RUNNING=1"
)

set "OLLAMA_HOST=127.0.0.1:11435"
set "OLLAMA_NO_CLOUD=1"
set "OLLAMA_MAX_LOADED_MODELS=2"
if defined OLLAMA_MODELS set "OLLAMA_MODELS=%OLLAMA_MODELS%"

if !OLLAMA_RUNNING! equ 0 (
    start "Ollama" /min "%OLLAMA%" serve
    echo [Snoopy] Waiting for Ollama...
    set "TRIES=0"
    :ollama_wait
    timeout /t 1 /nobreak >nul
    curl -s http://127.0.0.1:11435/api/tags >nul 2>&1
    if !errorlevel! neq 0 (
        set /a TRIES+=1
        if !TRIES! lss 20 goto :ollama_wait
        echo [Snoopy] WARNING: Ollama did not start. Check that port 11435 is free.
    ) else (
        echo [Snoopy] Ollama ready
    )
)

:: ---- Backend (serves frontend too) ----
echo [Snoopy] Starting backend server...
title Snoopy Chat
"%PYTHON%" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --log-level warning

echo.
echo [Snoopy] Server stopped.
pause
