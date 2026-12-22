@echo off
title ArchiCraft AI Studio Launcher
echo ===========================================================================
echo Starting ArchiCraft AI Studio Services Locally
echo ===========================================================================
set ARCHAI_USE_SQLITE=1
set ARCHAI_REQUIRE_AUTH=0
echo 1. Launching Python CAD Backend (http://127.0.0.1:8000)...
start "ArchiCraft Backend API (Port 8000)" cmd /k "set ARCHAI_USE_SQLITE=1 && set ARCHAI_REQUIRE_AUTH=0 && python -u api_server.py"

echo 2. Launching Vite React Frontend (http://localhost:5173)...
start "ArchiCraft Frontend (Port 5173)" cmd /k "npm --prefix frontend run dev"

echo.
echo ===========================================================================
echo Both servers have been launched in separate terminal windows:
echo   - Frontend Studio UI: http://localhost:5173
echo   - Backend CAD API:    http://127.0.0.1:8000
echo   - Direct Studio View: http://127.0.0.1:8000/
echo ===========================================================================
echo Keep the terminal windows open while using the application.
timeout /t 5
