@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" (
  echo Premier lancement : installation en cours...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup_windows.ps1"
  if errorlevel 1 ( echo Installation impossible. & pause & exit /b 1 )
)
if not exist ".env" copy ".env.example" ".env" >nul
start "" /min cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8765/"
".venv\Scripts\python.exe" -m app.main
pause
