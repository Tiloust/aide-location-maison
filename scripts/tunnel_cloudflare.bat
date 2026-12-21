@echo off
REM Expose UNIQUEMENT le port local de Locus via un tunnel HTTPS. Le jeton Bearer (LOCUS_API_TOKEN) reste obligatoire.
REM Prérequis : winget install Cloudflare.cloudflared
cloudflared tunnel --url http://127.0.0.1:8765 --no-autoupdate
