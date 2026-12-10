@echo off
start "Iringa TP - Backend" cmd /k "cd /d %~dp0backend && call .venv\Scripts\activate && uvicorn app.main:app --reload"
start "Iringa TP - Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
