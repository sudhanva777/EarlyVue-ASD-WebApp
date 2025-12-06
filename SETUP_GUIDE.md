# EarlyVue-ASD-WebApp Setup Guide

Complete guide to set up and run the EarlyVue ASD Screening application in an isolated virtual environment.

## 📋 Prerequisites

Before starting, ensure you have:

1. **Python 3.11+** installed
   - Download from: https://www.python.org/downloads/
   - Make sure to check "Add Python to PATH" during installation

2. **Node.js v16+** installed
   - Download from: https://nodejs.org/
   - This includes npm (Node Package Manager)

3. **Git** (optional, if cloning from repository)

## 🚀 Quick Setup (Windows)

### Step 1: Run Setup Script

Double-click `setup_venv.bat` or run it from command prompt:

```bash
setup_venv.bat
```

This script will:
- ✅ Create an isolated Python virtual environment in `backend\venv`
- ✅ Install all Python dependencies (Flask, MediaPipe, TensorFlow, etc.)
- ✅ Install all Node.js dependencies (React, Supabase, etc.)
- ✅ Verify all installations

**Note:** The virtual environment is completely isolated and won't affect other Python projects on your system.

### Step 2: Configure Environment Variables

Create a `.env` file in the project root (if it doesn't exist):

```env
# Supabase Configuration
REACT_APP_SUPABASE_URL=https://eovhilaldwbjwmvnosgq.supabase.co
REACT_APP_SUPABASE_ANON_KEY=your_supabase_anon_key_here

# Backend Configuration
REACT_APP_BACKEND_API_URL=http://localhost:5000
```

### Step 3: Run the Project

Double-click `run_project.bat` or run it from command prompt:

```bash
run_project.bat
```

This will:
- ✅ Start the Python Flask backend on port 5000
- ✅ Start the React frontend on port 3000
- ✅ Open both in separate terminal windows

## 🔧 Manual Setup (Alternative)

If you prefer manual setup or are on Linux/Mac:

### Python Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Upgrade pip
python -m pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

### Node.js Frontend Setup

```bash
# From project root directory
npm install
```

### Running the Application

**Terminal 1 - Backend:**
```bash
cd backend
venv\Scripts\activate  # Windows
# or: source venv/bin/activate  # Linux/Mac
python screening_api.py
```

**Terminal 2 - Frontend:**
```bash
npm start
```

## 📁 Project Structure

```
EarlyVue-ASD-WebApp-main/
├── backend/
│   ├── venv/                    # Python virtual environment (created by setup)
│   ├── requirements.txt          # Python dependencies
│   ├── screening_api.py         # Flask API entry point
│   ├── asd_eye_tracker_system/  # Eye tracking modules
│   ├── autism_prediction_model/  # ML models
│   └── screening_outputs/        # Generated reports
├── src/                          # React frontend source code
├── public/                       # Static assets
├── package.json                  # Node.js dependencies
├── setup_venv.bat                # Automated setup script
├── run_project.bat               # Run both servers
└── .env                          # Environment variables (create this)
```

## 🔍 Verifying Installation

### Check Python Virtual Environment

```bash
cd backend
venv\Scripts\activate
python --version
pip list
```

You should see all packages from `requirements.txt` listed.

### Check Node.js Dependencies

```bash
npm list --depth=0
```

You should see React, Supabase, and other dependencies.

## 🐛 Troubleshooting

### Issue: "Python is not recognized"

**Solution:** 
- Ensure Python is installed and added to PATH
- Try using `py` instead of `python` on Windows
- Restart your terminal after installing Python

### Issue: "npm is not recognized"

**Solution:**
- Ensure Node.js is installed
- Restart your terminal after installing Node.js
- Verify with `node --version` and `npm --version`

### Issue: "Failed to install Python packages"

**Solution:**
- Make sure you're in the virtual environment: `backend\venv\Scripts\activate`
- Upgrade pip: `python -m pip install --upgrade pip`
- Try installing packages individually to identify the problematic one

### Issue: "Port 5000 or 3000 already in use"

**Solution:**
- Close other applications using these ports
- Or modify the port in:
  - Backend: `screening_api.py` (change `app.run(port=5000)`)
  - Frontend: `.env` file (change `REACT_APP_BACKEND_API_URL`)

### Issue: "Module not found" errors

**Solution:**
- Ensure virtual environment is activated
- Reinstall dependencies: `pip install -r backend/requirements.txt`
- For frontend: `npm install`

## 🔒 Virtual Environment Isolation

The virtual environment in `backend\venv` is completely isolated:

- ✅ **Won't affect** other Python projects
- ✅ **Won't interfere** with system Python
- ✅ **Contains only** project-specific packages
- ✅ **Can be deleted** safely (just run `setup_venv.bat` again to recreate)

## 📝 Important Notes

1. **Always activate the virtual environment** before running Python scripts:
   ```bash
   backend\venv\Scripts\activate
   ```

2. **Keep the virtual environment** - Don't commit `backend\venv` to git (it's in `.gitignore`)

3. **Update dependencies** - If `requirements.txt` changes, run:
   ```bash
   pip install -r backend/requirements.txt
   ```

4. **Database Setup** - Make sure Supabase is configured (see `SUPABASE_SETUP.md`)

## 🎯 Next Steps

After setup:

1. ✅ Configure Supabase credentials in `.env`
2. ✅ Set up database tables (see `SUPABASE_SETUP.md`)
3. ✅ Run `run_project.bat` to start the application
4. ✅ Access the app at `http://localhost:3000`

## 📞 Support

For issues or questions:
- Check the main `README.md`
- Review `SUPABASE_SETUP.md` for database configuration
- Check backend logs in the terminal window

---

**Setup completed successfully!** 🎉

