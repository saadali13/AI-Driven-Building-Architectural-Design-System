# ============================================================================
# ArchiCraft AI Studio - Startup Script (PowerShell)
# Starts Python Backend on Port 8000 and frontend-v2 Vite on Port 5174
# ============================================================================

$ProjectRoot = $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend-v2"
# a new log file per start: an old server window can keep the previous one locked
$BackendLog = Join-Path $env:TEMP ("archicraft_backend_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".log")

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "Starting ArchiCraft AI Studio Services..." -ForegroundColor Cyan
Write-Host "============================================================================" -ForegroundColor Cyan

# 1. Stop every old ArchiCraft backend (several can run at once on Windows) and free ports 8000 and 5174
Write-Host "[1/4] Stopping old servers and checking ports 8000 and 5174..." -ForegroundColor Yellow
$OldBackends = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -and $_.CommandLine -match "api_server" -and $_.Name -match "^(python|py|pythonw)(\.exe)?$" }
foreach ($Proc in $OldBackends) {
    Write-Host "Stopping old backend (process $($Proc.ProcessId))..." -ForegroundColor Yellow
    Stop-Process -Id $Proc.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 1
$Ports = @(8000, 5174)
foreach ($Port in $Ports) {
    $Conns = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($Conns) {
        $Pids = $Conns | Select-Object -ExpandProperty OwningProcess -Unique
        foreach ($ProcId in $Pids) {
            if ($ProcId -gt 0) {
                Write-Host "Stopping process $ProcId on port $Port..." -ForegroundColor Yellow
                Stop-Process -Id $ProcId -Force -ErrorAction SilentlyContinue
            }
        }
    }
}

# 2. Verify Python CAD dependencies
Write-Host "[2/4] Verifying Python dependencies..." -ForegroundColor Yellow
$PythonCmd = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
& $PythonCmd -c "import shapely, matplotlib, ezdxf; print('Python CAD libraries verified.')"
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Missing Python CAD packages. Run: $PythonCmd -m pip install -r requirements.txt" -ForegroundColor Red
    exit 1
}

# 3. Launch Backend on Port 8000 and wait for 200
Write-Host "[3/4] Launching Python Backend on http://127.0.0.1:8000..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$ProjectRoot'; cmd /c '$PythonCmd api_server.py 2>&1' | Tee-Object -FilePath '$BackendLog'"

$Ready = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $Resp = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8000/api/config/public" -TimeoutSec 2
        if ($Resp.StatusCode -eq 200) {
            $Ready = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 1
    }
}

if (-not $Ready) {
    Write-Host "[ERROR] Backend did not become ready on http://127.0.0.1:8000 within 45 seconds." -ForegroundColor Red
    exit 1
}

Write-Host "Backend ready" -ForegroundColor Green
if (Test-Path $BackendLog) {
    $DbLine = Get-Content $BackendLog -ErrorAction SilentlyContinue | Select-String -Pattern "^\[db\]" | Select-Object -First 1
    if ($DbLine) {
        Write-Host $DbLine.Line -ForegroundColor Cyan
    }
}

# 4. Launch frontend-v2 on Port 5174
Write-Host "[4/4] Launching frontend-v2 on http://localhost:5174..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$FrontendDir'; npm run dev"

Write-Host "============================================================================" -ForegroundColor Cyan
Write-Host "Both servers started successfully!" -ForegroundColor Cyan
Write-Host "Backend API : http://127.0.0.1:8000" -ForegroundColor White
Write-Host "Frontend UI : http://localhost:5174" -ForegroundColor White
Write-Host "============================================================================" -ForegroundColor Cyan
