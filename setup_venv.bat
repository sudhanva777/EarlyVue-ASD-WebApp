@echo off
REM Setup script for EarlyVue-ASD-WebApp
REM Creates isolated virtual environment and installs all dependencies

echo ========================================
echo EarlyVue-ASD-WebApp Setup
echo ========================================
echo.

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.11+ from https://www.python.org/
    pause
    exit /b 1
)

REM Check Node.js installation
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js is not installed or not in PATH
    echo Please install Node.js v16+ from https://nodejs.org/
    pause
    exit /b 1
)

echo [1/4] Creating Python virtual environment...
if exist "backend\venv" (
    echo Virtual environment already exists. Removing old one...
    rmdir /s /q "backend\venv"
)
python -m venv backend\venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)
echo Virtual environment created successfully!
echo.

echo [2/4] Activating virtual environment and installing Python dependencies...
call backend\venv\Scripts\activate.bat
if errorlevel 1 (
    echo ERROR: Failed to activate virtual environment
    pause
    exit /b 1
)

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing Python packages from requirements.txt...
pip install -r backend\requirements.txt
if errorlevel 1 (
    echo ERROR: Failed to install Python dependencies
    pause
    exit /b 1
)
echo Python dependencies installed successfully!
echo.

echo [3/4] Installing Node.js dependencies...
cd ..
call npm install
if errorlevel 1 (
    echo ERROR: Failed to install Node.js dependencies
    pause
    exit /b 1
)
echo Node.js dependencies installed successfully!
echo.

echo [4/4] Setup complete!
echo.
echo ========================================
echo Next Steps:
echo ========================================
echo 1. Configure your .env file with Supabase credentials
echo 2. Run 'run_project.bat' to start both backend and frontend
echo.
echo Virtual environment location: backend\venv
echo This environment is isolated and won't affect other projects.
echo.
pause

