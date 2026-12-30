@echo off
title Snoopy Chat - Stopping
echo [Snoopy] Stopping Snoopy Chat services...

:: Stop the backend (uvicorn)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000.*LISTENING"') do (
    taskkill /pid %%a /f >nul 2>&1
    echo [Snoopy] Stopped backend (PID %%a)
)

:: Stop Ollama on port 11435 only (not system Ollama on 11434)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":11435.*LISTENING"') do (
    taskkill /pid %%a /f >nul 2>&1
    echo [Snoopy] Stopped Ollama (PID %%a)
)

:: Stop Neo4j (Java on bolt port 7687)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":7687.*LISTENING"') do (
    taskkill /pid %%a /f >nul 2>&1
    echo [Snoopy] Stopped Neo4j (PID %%a)
)

:: Stop MongoDB on 27017
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":27017.*LISTENING"') do (
    taskkill /pid %%a /f >nul 2>&1
    echo [Snoopy] Stopped MongoDB (PID %%a)
)

:: Stop any llama-server processes
taskkill /im llama-server.exe /f >nul 2>&1 && echo [Snoopy] Stopped llama-server

echo [Snoopy] All services stopped.
timeout /t 3
