@echo off
rem Onbeat dev launcher: backend (FastAPI :8000) + frontend (Vite :5173), then opens the app.
rem Double-click it, or run "start.bat" from the repo root. Close the two windows to stop.
setlocal
cd /d "%~dp0"

where ffmpeg >nul 2>&1 || (
  echo [Onbeat] ffmpeg is not on PATH. Install it ^(winget install Gyan.FFmpeg^) and try again.
  pause & exit /b 1
)
if not exist "backend\venv\Scripts\python.exe" (
  echo [Onbeat] Backend not set up. Run once:
  echo     cd backend ^&^& python -m venv venv ^&^& venv\Scripts\pip install -r requirements-dev.txt
  pause & exit /b 1
)
if not exist "frontend\node_modules" (
  echo [Onbeat] Installing frontend packages ^(first run only^)...
  pushd frontend & call npm install & popd
)

start "Onbeat backend" cmd /k "cd /d "%~dp0backend" && venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
start "Onbeat frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev -- --port 5173 --strictPort"

echo [Onbeat] Waiting for the backend...
set /a tries=0
:wait
set /a tries+=1
if %tries% gtr 60 (
  echo [Onbeat] Backend did not answer after 60s. Check the "Onbeat backend" window.
  pause & exit /b 1
)
timeout /t 1 /nobreak >nul
curl -s -o nul http://127.0.0.1:8000/api/health || goto wait

start "" http://localhost:5173
echo [Onbeat] Running at http://localhost:5173
endlocal
