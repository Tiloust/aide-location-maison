@echo off
chcp 65001 >nul
title Installation de Locus
cd /d "%~dp0"
echo ============================================
echo   Installation de Locus (gestion locative)
echo ============================================
echo.

set "PY="
where py >nul 2>&1 && ( py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12" )
if not defined PY if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"

if not defined PY (
  echo [1/4] Python n'est pas installe : installation automatique...
  where winget >nul 2>&1 && winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
  if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
  where py >nul 2>&1 && ( py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12" )
)
if not defined PY (
  echo      Telechargement de Python depuis python.org...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile \"$env:TEMP\python-setup.exe\""
  if exist "%TEMP%\python-setup.exe" "%TEMP%\python-setup.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
  if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY=%LocalAppData%\Programs\Python\Python312\python.exe"
)
if not defined PY (
  echo.
  echo ERREUR : Python n'a pas pu etre installe automatiquement.
  echo Installez-le a la main depuis https://www.python.org/downloads/ (cochez "Add python.exe to PATH"), puis relancez ce fichier.
  pause
  exit /b 1
)
echo [1/4] Python OK.

if not exist ".venv\Scripts\python.exe" (
  echo [2/4] Creation de l'environnement...
  %PY% -m venv .venv
  if errorlevel 1 ( echo ERREUR a la creation de l'environnement. & pause & exit /b 1 )
)
echo [3/4] Installation des composants (quelques minutes, internet requis)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 ( echo ERREUR pendant l'installation des composants. & pause & exit /b 1 )

if not exist ".env" (
  copy ".env.example" ".env" >nul
  for /f %%T in ('".venv\Scripts\python.exe" -c "import secrets;print(secrets.token_urlsafe(48))"') do set "TOKEN=%%T"
  powershell -NoProfile -Command "(Get-Content '.env') -replace '^LOCUS_API_TOKEN=.*', 'LOCUS_API_TOKEN=%TOKEN%' | Set-Content '.env' -Encoding UTF8"
)
".venv\Scripts\python.exe" -m app.cli init

echo [4/4] Creation du raccourci sur le Bureau...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Locus.lnk'); $s.TargetPath='%~dp0scripts\lancer_locus.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"

echo.
echo Installation terminee. Un raccourci "Locus" a ete cree sur le Bureau.
echo Lancement de Locus...
call "%~dp0scripts\lancer_locus.bat"
