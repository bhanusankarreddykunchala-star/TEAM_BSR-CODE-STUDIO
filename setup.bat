@echo off
setlocal
echo ============================================
echo  TEAM_BSR CODE STUDIO - Dependency Setup
echo ============================================

cd /d "%~dp0"

if not exist "backend\.env" (
    copy "backend\.env.example" "backend\.env" >nul
    echo Created backend\.env from backend\.env.example
)
if not exist "frontend\.env" (
    copy "frontend\.env.example" "frontend\.env" >nul
    echo Created frontend\.env from frontend\.env.example
)

echo [1/3] Setting up Python virtual environment...
cd backend
if not exist ".venv" (
    python -m venv .venv
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Backend dependency installation failed.
    exit /b 1
)

echo [2/3] Initializing SQLite database...
".venv\Scripts\python.exe" -c "from app.db.database import init_db; init_db(); print('Database initialized successfully.')"
if errorlevel 1 (
    echo Database initialization failed.
    exit /b 1
)

echo [3/3] Installing Frontend dependencies...
cd ..\frontend
call npm install
if errorlevel 1 (
    echo Frontend dependency installation failed.
    exit /b 1
)

echo ============================================
echo  Setup complete! Run start-app.bat to launch.
echo ============================================
endlocal
