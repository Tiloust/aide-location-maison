Set-Location (Join-Path $PSScriptRoot "..")
if (-not (Test-Path ".venv\Scripts\python.exe")) { & "$PSScriptRoot\setup_windows.ps1" }
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
Start-Job { Start-Sleep 4; Start-Process "http://127.0.0.1:8765/" } | Out-Null
& ".venv\Scripts\python.exe" -m app.main
