@echo off
setlocal
cd /d "%~dp0"
echo Launching TEAM_BSR CODE STUDIO (Backend + Frontend)...
start "TEAM_BSR Backend" cmd /k "cd /d "%~dp0" && call start-backend.bat"
timeout /t 2 /nobreak >nul
start "TEAM_BSR Frontend" cmd /k "cd /d "%~dp0" && call start-frontend.bat"
echo Backend:  http://127.0.0.1:8000/docs
echo Frontend: http://127.0.0.1:5173
endlocal
