Write-Host ">> Starting Pisces stable dev environment..."

Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force | Out-Null

# -----------------------
# KILL OLD PROCESSES (SAFE)
# -----------------------
Write-Host ">> Cleaning old processes on ports 8000 and 5173..."

foreach ($port in @(8000, 5173)) {
    try {
        $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        foreach ($conn in $connections) {
            try {
                Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
            }
            catch {}
        }
    }
    catch {
        Write-Host "[WARN] Could not clean port $port (non-blocking)"
    }
}

Get-Job | Remove-Job -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 2

# -----------------------
# CLEAR CACHE (SAFE)
# -----------------------
Write-Host ">> Clearing cache and vector store..."

$cacheDb = Join-Path $PSScriptRoot "backend\cache\cache.db"
$qdrantDir = Join-Path $PSScriptRoot "backend\local_qdrant"

try {
    if (Test-Path $cacheDb) {
        Remove-Item $cacheDb -Force -ErrorAction SilentlyContinue
    }

    if (Test-Path $qdrantDir) {
        Remove-Item $qdrantDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
catch {
    Write-Host "[WARN] Cache cleanup failed (non-blocking)"
}

# -----------------------
# BACKEND SETUP
# -----------------------
$backendDir = Join-Path $PSScriptRoot "backend"
Set-Location $backendDir

Write-Host ">> Setting up backend..."

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

& ".\.venv\Scripts\Activate.ps1"

pip install --upgrade pip | Out-Null

if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv sync
}
else {
    pip install -r requirements.txt
}

Write-Host ">> Running migrations..."

try {
    & ".\.venv\Scripts\alembic" upgrade head
}
catch {
    Write-Host "[WARN] Migration failed (non-blocking)"
}

# -----------------------
# START BACKEND
# -----------------------
Write-Host ">> Starting backend server..."

Start-Process powershell `
    -ArgumentList "-NoExit", "-Title", "Pisces Backend :8000", "-Command", `
    "Set-Location '$backendDir'; & '.\.venv\Scripts\python.exe' -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

Start-Sleep -Seconds 3

# -----------------------
# FRONTEND SETUP & START
# -----------------------
$frontendDir = Join-Path $PSScriptRoot "frontend"
Set-Location $frontendDir

Write-Host ">> Installing frontend dependencies..."

if (-not (Test-Path "node_modules")) {
    npm install
}

Write-Host ">> Starting frontend server..."

Start-Process powershell `
    -ArgumentList "-NoExit", "-Title", "Pisces Frontend :5173", "-Command", `
    "Set-Location '$frontendDir'; npm run dev"

# -----------------------
# FINAL STATUS
# -----------------------
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "[OK] SYSTEM READY"
Write-Host "     Backend  -> http://127.0.0.1:8000"
Write-Host "     Frontend -> http://localhost:5173"
Write-Host ""
Write-Host "Both servers are running in separate labelled terminal windows."
Write-Host "Close those windows to stop the servers."