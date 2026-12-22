# PowerShell launcher for ArchiCraft AI Studio
Write-Host "===========================================================================" -ForegroundColor Cyan
Write-Host "Starting ArchiCraft AI Studio Services Locally" -ForegroundColor Cyan
Write-Host "===========================================================================" -ForegroundColor Cyan

Write-Host "1. Launching Python CAD Backend on http://127.0.0.1:8000..." -ForegroundColor Yellow
$env:ARCHAI_USE_SQLITE = "1"
$env:ARCHAI_REQUIRE_AUTH = "0"
Start-Process -FilePath "cmd.exe" -ArgumentList "/k", "set ARCHAI_USE_SQLITE=1 && set ARCHAI_REQUIRE_AUTH=0 && python -u api_server.py" -WindowStyle Normal

Write-Host "2. Launching Vite React Frontend on http://localhost:5173..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k", "npm --prefix frontend run dev" -WindowStyle Normal

Write-Host ""
Write-Host "Both servers launched successfully!" -ForegroundColor Green
Write-Host " - Frontend Studio: http://localhost:5173" -ForegroundColor Green
Write-Host " - Backend API:     http://127.0.0.1:8000" -ForegroundColor Green
Write-Host " - Direct Studio:   http://127.0.0.1:8000/" -ForegroundColor Green
Write-Host "===========================================================================" -ForegroundColor Cyan
