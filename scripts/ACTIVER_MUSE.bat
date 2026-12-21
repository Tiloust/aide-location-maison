@echo off
chcp 65001 >nul
title Activer la connexion Muse (une seule fois)
cd /d "%~dp0\.."
net session >nul 2>&1
if errorlevel 1 (
  echo Autorisation administrateur requise : cliquez sur Oui dans la fenetre qui s'ouvre.
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
if not exist "%TS%" (
  echo [1/4] Installation de Tailscale (gratuit)...
  winget install -e --id Tailscale.Tailscale --silent --accept-package-agreements --accept-source-agreements
)
if not exist "%TS%" (
  echo Tailscale n'a pas pu etre installe automatiquement. Installez-le depuis https://tailscale.com/download puis relancez ce fichier.
  pause & exit /b 1
)

echo [2/4] Connexion a votre compte Tailscale : une page web va s'ouvrir, connectez-vous (compte gratuit, Google ou Microsoft).
"%TS%" up

echo [3/4] Ouverture de l'adresse securisee vers Locus (port 8765).
echo      Si une page web demande d'autoriser "Funnel", acceptez.
"%TS%" funnel --bg 8765

if not exist data mkdir data
"%TS%" funnel status > data\muse_infos.txt 2>&1
echo. >> data\muse_infos.txt
echo Jeton secret (a coller dans Muse, jamais dans le chat) : >> data\muse_infos.txt
for /f "tokens=1,* delims==" %%A in ('findstr /b "LOCUS_API_TOKEN=" .env') do echo %%B >> data\muse_infos.txt

echo [4/4] Termine. Voici vos informations (aussi enregistrees dans data\muse_infos.txt) :
echo ------------------------------------------------------------
type data\muse_infos.txt
echo ------------------------------------------------------------
echo Adresse a donner a Muse = l'adresse https://....ts.net affichee ci-dessus, suivie de /mcp/
echo Cette adresse ne change plus. Elle repond seulement quand Locus est ouvert sur ce PC.
pause
