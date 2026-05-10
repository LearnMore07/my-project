param(
    [int]$FrontendPort = 3000,
    [int]$BackendPort = 8787
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$Python = "D:\Programs\miniconda\envs\dl310\python.exe"
$Npm = "D:\Program Files\nodejs\npm.cmd"

if (-not (Test-Path $Python)) {
    throw "Python not found: $Python"
}

if (-not (Test-Path $Npm)) {
    throw "npm not found: $Npm"
}

Write-Host "Starting backend on http://127.0.0.1:$BackendPort ..."
Start-Process powershell.exe -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "cd '$BackendDir'; & '$Python' -m uvicorn app.main:app --host 0.0.0.0 --port $BackendPort"
)

Write-Host "Starting frontend on http://127.0.0.1:$FrontendPort ..."
Start-Process powershell.exe -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-Command",
    "cd '$Root'; `$env:VITE_API_BASE='http://127.0.0.1:$BackendPort'; & '$Npm' run dev -- --port $FrontendPort --host 0.0.0.0"
)

Write-Host ""
Write-Host "Frontend: http://127.0.0.1:$FrontendPort"
Write-Host "Backend:  http://127.0.0.1:$BackendPort/api/health"
Write-Host "Stop:     .\stop.ps1"
