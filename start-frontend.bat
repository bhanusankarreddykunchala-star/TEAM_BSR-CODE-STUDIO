@echo off
setlocal
cd /d "%~dp0frontend"
if not exist "node_modules" (
    echo node_modules not found. Please run setup.bat first.
    exit /b 1
)
echo Starting TEAM_BSR CODE STUDIO Frontend on http://127.0.0.1:5173 ...
call npm run dev -- --host 127.0.0.1 --port 5173
endlocal
