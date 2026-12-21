@echo off
chcp 65001 >nul
cd /d "%~dp0\.."
if not exist ".venv\Scripts\python.exe" echo Locus n'est pas encore installe : lancez INSTALLER_LOCUS.bat. & pause & exit /b 1
if not exist ".env" copy ".env.example" ".env" >nul
start "" /min cmd /c "timeout /t 5 >nul & start http://127.0.0.1:8765/"
echo Locus tourne. Laissez cette fenetre ouverte pendant l'utilisation (fermez-la pour arreter).
".venv\Scripts\python.exe" -m app.main
echo.
echo Locus s'est arrete. Si ce n'est pas voulu, faites une capture d'ecran du message ci-dessus.
pause
