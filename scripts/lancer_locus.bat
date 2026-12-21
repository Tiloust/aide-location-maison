@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" (
  echo Premier lancement : installation en cours...
  call "%~dp0..\INSTALLER_LOCUS.bat"
  exit /b
)
if not exist ".env" copy ".env.example" ".env" >nul
start "" /min cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8765/"
echo Locus tourne. Laissez cette fenetre ouverte pendant l'utilisation (fermez-la pour arreter).
".venv\Scripts\python.exe" -m app.main
pause
