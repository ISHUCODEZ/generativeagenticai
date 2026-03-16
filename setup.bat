@echo off
setlocal enabledelayedexpansion
title Setup Automation Pipeline

echo =======================================================
echo     AI Automation Pipeline - Setup Script
echo =======================================================
echo.

:: 1. Verify Prerequisites
echo Checking Prerequisites...
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in PATH. Please install Python 3.9+.
    exit /b 1
)

where npm >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Node.js (npm) is not installed or not in PATH. Please install Node.js.
    exit /b 1
)

:: 2. Setup Python Backend Environment
echo.
echo [1/3] Setting up Python Virtual Environment in /Backend...
cd Backend

if not exist "Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .
) else (
    echo Virtual environment already exists.
)

echo Activating virtual environment and installing dependencies...
call Scripts\activate.bat
python -m pip install --upgrade pip
if exist "requirements.txt" (
    pip install -r requirements.txt
) else (
    echo [WARNING] requirements.txt not found in Backend/
)

:: 3. Create .env if missing
if not exist ".env" (
    echo.
    echo Creating placeholder .env file...
    if exist ".env.example" (
        copy .env.example .env
    ) else (
        echo GROQ_API_KEY=your_groq_api_key_here > .env
        echo MODEL_NAME=qwen/qwen3-32b >> .env
        echo EXA_API_KEY=your_exa_api_key_here >> .env
    )
    echo [IMPORTANT] Please update Backend/.env with your actual API keys.
)

:: Return to root
cd ..

:: 4. Setup Node/Next.js Frontend Environment
echo.
echo [2/3] Setting up Node.js Environment in /gen-ai-frontend...
cd gen-ai-frontend

echo Installing npm dependencies...
call npm install

:: Return to root
cd ..

:: 5. Completion
echo.
echo =======================================================
echo [3/3] Setup Complete!
echo =======================================================
echo.
echo To run the pipeline, open two separate terminals:
echo.
echo Terminal 1 (Backend):
echo   cd Backend
echo   Scripts\python.exe main.py
echo.
echo Terminal 2 (Frontend Interface):
echo   cd gen-ai-frontend
echo   npm run dev
echo.
pause
