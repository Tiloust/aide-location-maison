@echo off
if /i not "%~1"=="run" (
  start "Installation de Locus" cmd /k call "%~f0" run
  exit /b
)
chcp 65001 >nul
title Installation de Locus
cd /d "%~dp0"
echo ============================================
echo   Installation de Locus (gestion locative)
echo ============================================
echo Dossier : %CD%
echo.

if not exist requirements.txt echo ERREUR : ce fichier doit rester dans le dossier extrait du ZIP (a cote du dossier app). Ne le lancez pas depuis l'interieur du ZIP. & goto fin

set "MODE="
set "PYEXE=%LocalAppData%\Programs\Python\Python312\python.exe"
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 set "MODE=py"
if not defined MODE if exist "%PYEXE%" set "MODE=exe"
if defined MODE goto havepy

echo [1/4] Python 3.12 absent : installation automatique...
where winget >nul 2>&1
if not errorlevel 1 winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 set "MODE=py"
if not defined MODE if exist "%PYEXE%" set "MODE=exe"
if defined MODE goto havepy

echo      Telechargement de Python depuis python.org...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile ($env:TEMP+'\python-setup.exe')"
if exist "%TEMP%\python-setup.exe" "%TEMP%\python-setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
if exist "%PYEXE%" set "MODE=exe"
if defined MODE goto havepy
echo.
echo ERREUR : Python n'a pas pu etre installe automatiquement.
echo Installez-le a la main : https://www.python.org/downloads/ (cochez "Add python.exe to PATH"), puis relancez ce fichier.
goto fin

:havepy
echo [1/4] Python trouve (mode %MODE%).
if exist ".venv\Scripts\python.exe" goto havevenv
echo [2/4] Creation de l'environnement...
if "%MODE%"=="py" py -3.12 -m venv .venv
if "%MODE%"=="exe" "%PYEXE%" -m venv .venv
if not exist ".venv\Scripts\python.exe" echo ERREUR a la creation de l'environnement. & goto fin

:havevenv
echo [3/4] Installation des composants (quelques minutes, internet requis)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 echo ERREUR pendant l'installation des composants (voir le message ci-dessus). & goto fin

if not exist ".env" copy ".env.example" ".env" >nul
powershell -NoProfile -Command "$t=& '.venv\Scripts\python.exe' -c 'import secrets;print(secrets.token_urlsafe(48))'; (Get-Content '.env') -replace '^LOCUS_API_TOKEN=.*',('LOCUS_API_TOKEN='+$t) | Set-Content '.env' -Encoding UTF8"
".venv\Scripts\python.exe" -m app.cli init
if errorlevel 1 echo ERREUR a l'initialisation de la base (voir le message ci-dessus). & goto fin

echo [4/4] Creation du raccourci sur le Bureau...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Locus.lnk'); $s.TargetPath='%~dp0scripts\lancer_locus.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"

echo.
echo Installation terminee. Un raccourci Locus a ete cree sur le Bureau.
echo Lancement de Locus...
call "%~dp0scripts\lancer_locus.bat"

:fin
echo.
echo (Cette fenetre reste ouverte : faites une capture d'ecran si besoin, puis fermez-la.)
