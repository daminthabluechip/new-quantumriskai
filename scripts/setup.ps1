# Installs backend and frontend dependencies. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

Write-Host '== Backend: creating virtual environment and installing packages ==' -ForegroundColor Cyan
Push-Location (Join-Path $root 'backend')
try {
    if (-not (Test-Path '.venv\Scripts\python.exe')) { python -m venv .venv }
    & .\.venv\Scripts\python.exe -m pip install --upgrade pip
    & .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }
} finally { Pop-Location }

Write-Host '== Frontend: installing npm packages ==' -ForegroundColor Cyan
Push-Location (Join-Path $root 'frontend')
try {
    npm ci
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed' }
} finally { Pop-Location }

$envFile = Join-Path $root '.env'
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $root '.env.example') $envFile
    Write-Host 'Created .env from .env.example' -ForegroundColor Yellow
}

Write-Host 'Setup complete.' -ForegroundColor Green
