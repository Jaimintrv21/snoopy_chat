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
    echo [Snoopy] Loading paths from runtime\paths.json...
    powershell -NoProfile -Command "$raw = [IO.File]::ReadAllText('%ROOT%runtime\paths.json', [Text.Encoding]::UTF8); if ($raw[0] -eq [char]0xFEFF) { $raw = $raw.Substring(1) }; $j = $raw | ConvertFrom-Json; $j.PSObject.Properties | ForEach-Object { $_.Name + '=' + $_.Value }" > "%TEMP%\snoopy_env.txt"
    for /f "usebackq tokens=1,* delims==" %%a in ("%TEMP%\snoopy_env.txt") do (
        if "%%a"=="python" set "PYTHON=%%b"
        if "%%a"=="node" set "NODE=%%b"
        if "%%a"=="mongod" set "MONGOD=%%b"
        if "%%a"=="neo4j" set "NEO4J=%%b"
        if "%%a"=="java_home" set "JAVA_HOME=%%b"
        if "%%a"=="ollama" set "OLLAMA=%%b"
        if "%%a"=="ollama_models" set "OLLAMA_MODELS=%%b"
    )
    del "%TEMP%\snoopy_env.txt" >nul 2>&1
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
call :start_mongo

:: ---- Neo4j ----
call :start_neo4j

:: ---- Ollama ----
call :start_ollama

:: ---- Detect LAN IP ----
set "LAN_IP="
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /R "IPv4.*[0-9][0-9]*\.[0-9][0-9]*\.[0-9]"') do (
    for /f "tokens=1" %%b in ("%%a") do (
        if not "%%b"=="127.0.0.1" (
            if not defined LAN_IP set "LAN_IP=%%b"
        )
    )
)

:: ---- Backend (serves frontend too) ----
echo [Snoopy] Starting backend server...
echo.
echo   ===================================================
echo     Snoopy Chat is ready!
echo     Local:   http://127.0.0.1:8000
if defined LAN_IP (
echo     Network: http://!LAN_IP!:8000
)
echo   ===================================================
echo.
title Snoopy Chat
"%PYTHON%" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --log-level warning

echo.
echo [Snoopy] Server stopped.
pause
goto :eof

:: ============================================================
:: Subroutines (goto loops are safe here, outside if blocks)
:: ============================================================

:start_mongo
echo [Snoopy] Starting MongoDB...
tasklist /fi "imagename eq mongod.exe" 2>nul | find /i "mongod.exe" >nul
if !errorlevel! equ 0 (
    echo [Snoopy] MongoDB already running
    goto :eof
)
start "MongoDB" /min "%MONGOD%" --dbpath "%DATA%\mongo" --bind_ip 127.0.0.1 --port 27017 --logpath "%LOGS%\mongod.log" --logappend
echo [Snoopy] Waiting for MongoDB...
set "TRIES=0"
:mongo_wait
timeout /t 1 /nobreak >nul
powershell -NoProfile -Command "try { $c = New-Object Net.Sockets.TcpClient('127.0.0.1',27017); $c.Close(); exit 0 } catch { exit 1 }"
if !errorlevel! equ 0 (
    echo [Snoopy] MongoDB ready
    goto :eof
)
set /a TRIES+=1
if !TRIES! lss 15 goto :mongo_wait
echo [Snoopy] WARNING: MongoDB did not start. Check %LOGS%\mongod.log
goto :eof

:start_neo4j
if not defined NEO4J (
    echo [Snoopy] Neo4j not configured, skipping
    goto :eof
)
echo [Snoopy] Starting Neo4j...
tasklist /fi "imagename eq java.exe" 2>nul | find /i "java.exe" >nul
if !errorlevel! equ 0 (
    netstat -ano 2>nul | findstr ":7687.*LISTENING" >nul
    if !errorlevel! equ 0 (
        echo [Snoopy] Neo4j already running
        goto :eof
    )
)
if not exist "%DATA%\neo4j" mkdir "%DATA%\neo4j"
start "Neo4j" /min cmd /c "set "JAVA_HOME=!JAVA_HOME!" && call "!NEO4J!" console > "%LOGS%\neo4j.log" 2>&1"
echo [Snoopy] Waiting for Neo4j...
set "TRIES=0"
:neo4j_wait
timeout /t 2 /nobreak >nul
powershell -NoProfile -Command "try { $c = New-Object Net.Sockets.TcpClient('127.0.0.1',7687); $c.Close(); exit 0 } catch { exit 1 }"
if !errorlevel! equ 0 (
    echo [Snoopy] Neo4j ready
    goto :eof
)
set /a TRIES+=1
if !TRIES! lss 15 goto :neo4j_wait
echo [Snoopy] WARNING: Neo4j did not start. Check %LOGS%\neo4j.log
goto :eof

:start_ollama
echo [Snoopy] Starting Ollama...
tasklist /fi "imagename eq ollama.exe" 2>nul | find /i "ollama.exe" >nul
if !errorlevel! equ 0 (
    echo [Snoopy] Ollama already running
    goto :eof
)
set "OLLAMA_HOST=127.0.0.1:11435"
set "OLLAMA_NO_CLOUD=1"
set "OLLAMA_MAX_LOADED_MODELS=2"
start "Ollama" /min "%OLLAMA%" serve
echo [Snoopy] Waiting for Ollama...
set "TRIES=0"
:ollama_wait
timeout /t 1 /nobreak >nul
curl -s http://127.0.0.1:11435/api/tags >nul 2>&1
if !errorlevel! equ 0 (
    echo [Snoopy] Ollama ready
    goto :eof
)
set /a TRIES+=1
if !TRIES! lss 20 goto :ollama_wait
echo [Snoopy] WARNING: Ollama did not start. Check that port 11435 is free.
goto :eof
