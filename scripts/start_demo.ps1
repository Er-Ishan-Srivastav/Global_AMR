# Turnkey local launcher for Global AMR Data Hub (Windows PowerShell)
# Starts FastAPI (127.0.0.1:8000) and Vite React dashboard (localhost:5173).
param(
    [ValidateSet("real", "mock")]
    [string]$DataMode = "real",
    [int]$ApiPort = 8000,
    [int]$WebPort = 5173
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$Uvicorn = Join-Path $RepoRoot ".venv\Scripts\uvicorn.exe"
$Scorecard = Join-Path $RepoRoot "data\gold\multisource_dq_scorecard.json"

if (-not (Test-Path $Uvicorn)) {
    throw "Missing virtualenv uvicorn at $Uvicorn. Create .venv and install requirements.txt first."
}
if ($DataMode -eq "real" -and -not (Test-Path $Scorecard)) {
    throw "DATA_MODE=real requested, but missing $Scorecard. Run scripts/run_multisource_dq.py first (or pass -DataMode mock)."
}

Write-Host "Starting Global AMR Data Hub (DATA_MODE=$DataMode)..." -ForegroundColor Cyan
Write-Host "  API / OpenAPI: http://127.0.0.1:$ApiPort/docs"
Write-Host "  Dashboard UI:  http://localhost:$WebPort"

$env:DATA_MODE = $DataMode
$env:PYTHONPATH = Join-Path $RepoRoot "src"

$apiProc = Start-Process -FilePath $Uvicorn `
    -ArgumentList @("amr_platform.serving.api:app", "--host", "127.0.0.1", "--port", "$ApiPort") `
    -WorkingDirectory $RepoRoot -PassThru -NoNewWindow

$webProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList @("run", "dev", "--", "--port", "$WebPort") `
    -WorkingDirectory (Join-Path $RepoRoot "frontend") -PassThru -NoNewWindow

Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Yellow
try {
    Wait-Process -Id @($apiProc.Id, $webProc.Id)
} finally {
    foreach ($proc in @($apiProc, $webProc)) {
        if ($proc -and -not $proc.HasExited) {
            Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
        }
    }
    Write-Host "Stopped Global AMR Data Hub services." -ForegroundColor Green
}
