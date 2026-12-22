@echo off
setlocal

set "PROJECT_ROOT=%~dp0"

echo Starting Self-Evaluating AI Agent...
start "Ollama Service" cmd /k "ollama serve"
timeout /t 3 /nobreak >nul

start "Agent Backend" cmd /k "cd /d "%PROJECT_ROOT%" && python -m uvicorn api:app --host 127.0.0.1 --port 8010"
timeout /t 3 /nobreak >nul

start "Agent Frontend" cmd /k "cd /d "%PROJECT_ROOT%ui" && npm.cmd run dev -- --host 127.0.0.1 --port 5173"
timeout /t 4 /nobreak >nul

start "" "http://127.0.0.1:5173"
exit /b 0
