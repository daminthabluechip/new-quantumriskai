# Runs engine tests, backend tests, frontend type check and frontend tests. Exits non-zero on failure.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$failed = @()

# The engine has no environment of its own yet; it runs with the backend's Python,
# which already contains its only dependencies (numpy, pytest). Nothing is installed.
Write-Host '== Engine tests (pytest) ==' -ForegroundColor Cyan
Push-Location (Join-Path $root 'engine')
try {
    & (Join-Path $root 'backend\.venv\Scripts\python.exe') -m pytest
    if ($LASTEXITCODE -ne 0) { $failed += 'engine tests' }
} finally { Pop-Location }

Write-Host '== Backend tests (pytest) ==' -ForegroundColor Cyan
Push-Location (Join-Path $root 'backend')
try {
    & .\.venv\Scripts\python.exe -m pytest
    if ($LASTEXITCODE -ne 0) { $failed += 'backend tests' }
} finally { Pop-Location }

Push-Location (Join-Path $root 'frontend')
try {
    Write-Host '== Frontend type check ==' -ForegroundColor Cyan
    npm run typecheck
    if ($LASTEXITCODE -ne 0) { $failed += 'frontend type check' }

    Write-Host '== Frontend tests (vitest) ==' -ForegroundColor Cyan
    npm test
    if ($LASTEXITCODE -ne 0) { $failed += 'frontend tests' }
} finally { Pop-Location }

if ($failed.Count -gt 0) {
    Write-Host "FAILED: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host 'All tests passed.' -ForegroundColor Green
