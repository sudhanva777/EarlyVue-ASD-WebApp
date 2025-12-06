@echo off
REM Verification script to check if setup is complete

echo ========================================
echo EarlyVue-ASD-WebApp Setup Verification
echo ========================================
echo.

set ERRORS=0

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [X] Python is not installed or not in PATH
    set /a ERRORS+=1
) else (
    echo [OK] Python is installed
    python --version
)

REM Check Node.js
node --version >nul 2>&1
if errorlevel 1 (
    echo [X] Node.js is not installed or not in PATH
    set /a ERRORS+=1
) else (
    echo [OK] Node.js is installed
    node --version
)

REM Check virtual environment
if exist "backend\venv\Scripts\python.exe" (
    echo [OK] Python virtual environment exists
) else (
    echo [X] Python virtual environment not found
    echo      Run 'setup_venv.bat' to create it
    set /a ERRORS+=1
)

REM Check node_modules
if exist "node_modules" (
    echo [OK] Node.js dependencies installed
) else (
    echo [X] Node.js dependencies not installed
    echo      Run 'setup_venv.bat' to install them
    set /a ERRORS+=1
)

REM Check .env file
if exist ".env" (
    echo [OK] .env file exists
) else (
    echo [!] .env file not found (optional, but recommended)
    echo      Create .env file with Supabase credentials
)

echo.
if %ERRORS% EQU 0 (
    echo ========================================
    echo Setup verification: PASSED
    echo ========================================
    echo You can now run 'run_project.bat' to start the application
) else (
    echo ========================================
    echo Setup verification: FAILED
    echo ========================================
    echo Please fix the errors above and run 'setup_venv.bat'
)
echo.
pause

