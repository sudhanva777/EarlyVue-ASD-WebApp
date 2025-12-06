@echo off
REM Run script for EarlyVue-ASD-WebApp
REM Starts both Python backend and React frontend

echo ========================================
echo Starting EarlyVue-ASD-WebApp
echo ========================================
echo.

REM Check if virtual environment exists
if not exist "backend\venv\Scripts\activate.bat" (
    echo ERROR: Virtual environment not found!
    echo Please run 'setup_venv.bat' first to set up the project.
    pause
    exit /b 1
)

REM Check if node_modules exists
if not exist "node_modules" (
    echo ERROR: Node.js dependencies not installed!
    echo Please run 'setup_venv.bat' first to install dependencies.
    pause
    exit /b 1
)

echo Starting Python Backend (Flask API)...
start "EarlyVue Backend" cmd /k "cd backend && call venv\Scripts\activate.bat && python screening_api.py"

echo Waiting for backend to initialize...
timeout /t 3 /nobreak >nul

echo Starting React Frontend...
start "EarlyVue Frontend" cmd /k "npm start"

echo.
echo ========================================
echo Both servers are starting!
echo ========================================
echo Backend API: http://localhost:5000
echo Frontend App: http://localhost:3000
echo.
echo Press any key to close this window (servers will continue running)
pause >nul

