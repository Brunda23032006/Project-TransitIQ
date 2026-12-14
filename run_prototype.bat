@echo off
echo ==============================================
echo   Starting TransitIQ Prototype (Full Stack)
echo ==============================================
echo Starting Backend on http://localhost:8000 (Docs: http://localhost:8000/docs)
start "TransitIQ Backend" cmd /k "cd /d %~dp0backend && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

echo Starting Frontend on http://localhost:5173
start "TransitIQ Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Both servers have been launched in separate windows!
echo Open your browser at: http://localhost:5173
echo.
pause
