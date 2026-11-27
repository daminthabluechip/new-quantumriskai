# Verifies a RUNNING backend the way the browser frontend calls it:
# health, version and catalog endpoints, plus the CORS headers for the Vite origin.
param(
    [string]$BaseUrl = 'http://localhost:8000',
    [string]$Origin = 'http://localhost:5173'
)
$ErrorActionPreference = 'Stop'
$failures = 0

function Test-Endpoint([string]$Path) {
    $url = "$BaseUrl/api/v1$Path"
    try {
        $r = Invoke-WebRequest -Uri $url -Headers @{ Origin = $Origin } -UseBasicParsing -TimeoutSec 5
        $allow = $r.Headers['Access-Control-Allow-Origin']
        $ok = ($r.StatusCode -eq 200) -and ($allow -eq $Origin)
        $mark = if ($ok) { 'PASS' } else { 'FAIL' }
        Write-Host ("{0}  GET {1}  status={2}  CORS allow-origin={3}" -f $mark, $Path, $r.StatusCode, $allow)
        return $ok, $r
    } catch {
        Write-Host "FAIL  GET $Path  $($_.Exception.Message)" -ForegroundColor Red
        return $false, $null
    }
}

$ok, $health = Test-Endpoint '/health'
if (-not $ok) { $failures++ } else {
    $body = $health.Content | ConvertFrom-Json
    Write-Host "      health.status = $($body.status); components: $(($body.components | ForEach-Object { "$($_.name)=$($_.status)" }) -join ', ')"
}
$ok, $null = Test-Endpoint '/version'; if (-not $ok) { $failures++ }
$ok, $null = Test-Endpoint '/catalog'; if (-not $ok) { $failures++ }

if ($failures -gt 0) {
    Write-Host "$failures check(s) failed. Is the backend running (scripts\start-backend.ps1)?" -ForegroundColor Red
    exit 1
}
Write-Host 'API connection verified.' -ForegroundColor Green
