$ErrorActionPreference = "Stop"

Write-Host "Starting Scam Intelligence & Investigation Platform..."

$backend = Start-Process -FilePath python -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" -PassThru
$frontend = Start-Process -FilePath cmd.exe -ArgumentList "/c", "cd frontend && npm run dev -- --host 127.0.0.1 --port 5173" -PassThru

Write-Host "Backend API running on http://127.0.0.1:8000"
Write-Host "Frontend UI running on http://127.0.0.1:5173"
Write-Host "Press Ctrl+C to stop both servers."

try {
    Wait-Process -Id $backend.Id, $frontend.Id
} finally {
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
}
