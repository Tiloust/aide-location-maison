@echo off
cd /d "%~dp0\.."
".venv\Scripts\python.exe" -m app.cli backup
echo Archive ZIP creee dans data\backups. Chiffrez-la avec 7-Zip (AES-256) avant tout envoi hors du PC.
pause
