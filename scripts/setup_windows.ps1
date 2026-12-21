$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { Write-Host "Python 3.12+ est requis : https://www.python.org/downloads/ (cocher 'Add to PATH')"; exit 1 }
py -3.12 -m venv .venv
& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
if (-not (Test-Path ".env")) {
  Copy-Item ".env.example" ".env"
  $token = & ".venv\Scripts\python.exe" -c "import secrets;print(secrets.token_urlsafe(48))"
  (Get-Content ".env") -replace "^LOCUS_API_TOKEN=.*", "LOCUS_API_TOKEN=$token" | Set-Content ".env" -Encoding UTF8
}
& ".venv\Scripts\python.exe" -m app.cli init
Write-Host "Installation terminée. Double-cliquez sur scripts\lancer_locus.bat"
