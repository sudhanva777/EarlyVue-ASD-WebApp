#!/bin/bash
# Run script for EarlyVue-ASD-WebApp (Linux/Mac)
# Starts both Python backend and React frontend

echo "========================================"
echo "Starting EarlyVue-ASD-WebApp"
echo "========================================"
echo ""

# Check if virtual environment exists
if [ ! -f "backend/venv/bin/activate" ]; then
    echo "ERROR: Virtual environment not found!"
    echo "Please run './setup_venv.sh' first to set up the project."
    exit 1
fi

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "ERROR: Node.js dependencies not installed!"
    echo "Please run './setup_venv.sh' first to install dependencies."
    exit 1
fi

echo "Starting Python Backend (Flask API)..."
cd backend
source venv/bin/activate
python screening_api.py &
BACKEND_PID=$!
cd ..

echo "Waiting for backend to initialize..."
sleep 3

echo "Starting React Frontend..."
npm start &
FRONTEND_PID=$!

echo ""
echo "========================================"
echo "Both servers are starting!"
echo "========================================"
echo "Backend API: http://localhost:5000"
echo "Frontend App: http://localhost:3000"
echo ""
echo "Press Ctrl+C to stop both servers"
echo ""

# Wait for user interrupt
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait

