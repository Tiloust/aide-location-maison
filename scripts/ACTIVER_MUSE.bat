@echo off
if /i not "%~1"=="run" (
  net session >nul 2>&1
  if errorlevel 1 (
    echo Autorisation administrateur requise : cliquez sur Oui dans la fenetre Windows qui va s'ouvrir.
    powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/k','call ""%~f0"" run' -Verb RunAs"
    exit /b
  )
  start "Activer Muse" cmd /k call "%~f0" run
  exit /b
)
chcp 65001 >nul
title Activer la connexion Muse
cd /d "%~dp0\.."
echo ============================================
echo   Activation de la connexion Muse
echo ============================================
echo Dossier : %CD%
echo.

set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
if exist "%TS%" goto havets
echo [1/4] Installation de Tailscale (gratuit)...
where winget >nul 2>&1
if errorlevel 1 echo winget est absent de ce PC. Installez Tailscale a la main : https://tailscale.com/download/windows puis relancez ce fichier. & goto fin
winget install -e --id Tailscale.Tailscale --accept-package-agreements --accept-source-agreements
if not exist "%TS%" echo Tailscale n'est pas installe. Installez-le a la main : https://tailscale.com/download/windows puis relancez ce fichier. & goto fin

:havets
echo [1/4] Tailscale present.
echo.
echo [2/4] Connexion au compte Tailscale...
"%TS%" status
echo.
echo Si ci-dessus on lit "Logged out" ou "NeedsLogin" : cliquez sur l'icone Tailscale pres de l'horloge (fleche ^ en bas a droite), puis "Log in", connectez-vous (Google ou Microsoft, compte gratuit).
echo Quand c'est fait, appuyez sur une touche ici.
pause
"%TS%" status
echo.

echo [3/4] Ouverture de l'adresse securisee vers Locus (port 8765).
echo      Si un lien https://login.tailscale.com/... s'affiche, ouvrez-le dans le navigateur et acceptez d'activer "Funnel", puis relancez ce fichier.
"%TS%" funnel --bg 8765
echo.
"%TS%" funnel status

if not exist data mkdir data
"%TS%" funnel status > data\muse_infos.txt 2>&1
echo. >> data\muse_infos.txt
echo Jeton secret (a coller dans le champ securise de Muse, jamais dans le chat) : >> data\muse_infos.txt
for /f "tokens=1,* delims==" %%A in ('findstr /b "LOCUS_API_TOKEN=" .env') do echo %%B >> data\muse_infos.txt

echo.
echo [4/4] Resume (enregistre aussi dans data\muse_infos.txt) :
echo ------------------------------------------------------------
type data\muse_infos.txt
echo ------------------------------------------------------------
echo Adresse a donner a Muse = l'adresse https://....ts.net ci-dessus, suivie de /mcp/
echo Elle ne change plus. Elle repond seulement quand Locus est ouvert sur ce PC.

:fin
echo.
echo (Cette fenetre reste ouverte : faites une capture d'ecran si besoin.)
