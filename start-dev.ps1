# VeriTrust AI — Local Development Launcher (Windows PowerShell)
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"

Write-Host "Starting VeriTrust AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$BackendJob = Start-Process -FilePath (Join-Path $BackendDir ".venv\Scripts\python.exe") `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
  -WorkingDirectory $BackendDir -PassThru

Write-Host "Starting VeriTrust AI Frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
$FrontendJob = Start-Process -FilePath "npm.cmd" `
  -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
  -WorkingDirectory $FrontendDir -PassThru

Write-Host ""
Write-Host "VeriTrust AI is running!" -ForegroundColor Green
Write-Host "  Frontend: http://127.0.0.1:5173"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C or close windows to stop."

try {
    Wait-Process -Id $BackendJob.Id, $FrontendJob.Id
} finally {
    Stop-Process -Id $BackendJob.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $FrontendJob.Id -ErrorAction SilentlyContinue
}
