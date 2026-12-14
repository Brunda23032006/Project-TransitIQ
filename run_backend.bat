@echo off
echo ==============================================
echo   Starting TransitIQ Backend Server
echo ==============================================
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
pause
