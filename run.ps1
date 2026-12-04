# One-command Windows PowerShell launcher for Scam Intelligence & Investigation Platform
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "Starting Scam Intelligence & Investigation Platform..." -ForegroundColor Cyan

# Resolve Python interpreter (prefer local .venv, or existing Python with dependencies)
$PythonBin = $null
$VenvPython = Join-Path $RootDir ".venv\Scripts\python.exe"
if (Test-Path $VenvPython) {
    $PythonBin = $VenvPython
} else {
    foreach ($candidate in @("python", "python3")) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($cmd) {
            & $cmd.Source -c "import uvicorn, fastapi, networkx, reportlab, matplotlib" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $PythonBin = $cmd.Source
                break
            }
        }
    }
    if (-not $PythonBin) {
        $sysPy = (Get-Command python -ErrorAction SilentlyContinue)
        if (-not $sysPy) { $sysPy = (Get-Command python3 -ErrorAction SilentlyContinue) }
        if (-not $sysPy) {
            throw "Python 3.10+ is required."
        }
        Write-Host "[Setup] Creating .venv and installing requirements.txt..." -ForegroundColor Yellow
        & $sysPy.Source -m venv (Join-Path $RootDir ".venv")
        $PythonBin = $VenvPython
        & $PythonBin -m pip install -r (Join-Path $RootDir "requirements.txt")
    }
}

$NodeModules = Join-Path $RootDir "frontend\node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "[Setup] Installing frontend dependencies via npm ci..." -ForegroundColor Yellow
    Push-Location (Join-Path $RootDir "frontend")
    try {
        npm ci --no-audit --no-fund
    } finally {
        Pop-Location
    }
}

Write-Host "[1/2] Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $PythonBin -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $RootDir -PassThru -NoNewWindow

Write-Host "[2/2] Starting Vite frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
$FrontendProc = Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" -WorkingDirectory (Join-Path $RootDir "frontend") -PassThru -NoNewWindow

try {
    Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
} finally {
    Write-Host "Shutting down services..." -ForegroundColor Yellow
    if ($BackendProc -and -not $BackendProc.HasExited) { Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($FrontendProc -and -not $FrontendProc.HasExited) { Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue }
}
