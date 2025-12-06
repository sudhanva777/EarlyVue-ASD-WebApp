#!/bin/bash
# Setup script for EarlyVue-ASD-WebApp (Linux/Mac)
# Creates isolated virtual environment and installs all dependencies

echo "========================================"
echo "EarlyVue-ASD-WebApp Setup"
echo "========================================"
echo ""

# Check Python installation
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed or not in PATH"
    echo "Please install Python 3.11+ from https://www.python.org/"
    exit 1
fi

# Check Node.js installation
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed or not in PATH"
    echo "Please install Node.js v16+ from https://nodejs.org/"
    exit 1
fi

echo "[1/4] Creating Python virtual environment..."
if [ -d "backend/venv" ]; then
    echo "Virtual environment already exists. Removing old one..."
    rm -rf backend/venv
fi

python3 -m venv backend/venv
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to create virtual environment"
    exit 1
fi
echo "Virtual environment created successfully!"
echo ""

echo "[2/4] Activating virtual environment and installing Python dependencies..."
source backend/venv/bin/activate
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to activate virtual environment"
    exit 1
fi

echo "Upgrading pip..."
python -m pip install --upgrade pip

echo "Installing Python packages from requirements.txt..."
pip install -r backend/requirements.txt
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install Python dependencies"
    exit 1
fi
echo "Python dependencies installed successfully!"
echo ""

echo "[3/4] Installing Node.js dependencies..."
npm install
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to install Node.js dependencies"
    exit 1
fi
echo "Node.js dependencies installed successfully!"
echo ""

echo "[4/4] Setup complete!"
echo ""
echo "========================================"
echo "Next Steps:"
echo "========================================"
echo "1. Configure your .env file with Supabase credentials"
echo "2. Run './run_project.sh' to start both backend and frontend"
echo ""
echo "Virtual environment location: backend/venv"
echo "This environment is isolated and won't affect other projects."
echo ""

