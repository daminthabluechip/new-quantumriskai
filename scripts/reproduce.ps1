# Replays a recorded run and compares its results exactly. Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File scripts\reproduce.ps1 <run id, run folder or manifest file>
# Exit code 0: identical. 1: results differ. 2: error.
param([Parameter(Mandatory = $true)][string]$Run)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { Write-Host 'Run scripts\setup.ps1 first.' -ForegroundColor Red; exit 2 }

if (Test-Path $Run) { $Run = (Resolve-Path $Run).Path }
Push-Location (Join-Path $root 'engine\src')
try {
    & $python -B -m quantumrisk.tracking replay $Run
    $code = $LASTEXITCODE
} finally { Pop-Location }
exit $code
