#!/bin/bash

# Exit on error
set -e

echo "==========================================="
echo " Autonomous IT Job Search Agent Setup"
echo "==========================================="

# 1. Check Python version (requires 3.11+)
PYTHON_CMD="python3"
if ! command -v $PYTHON_CMD &> /dev/null; then
    echo "python3 could not be found. Please install Python 3.11 or higher."
    exit 1
fi

PYTHON_VERSION=$($PYTHON_CMD -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
PYTHON_MAJOR=${PYTHON_VERSION%.*}
PYTHON_MINOR=${PYTHON_VERSION#*.}
if [ "$PYTHON_MAJOR" -lt 3 ] || { [ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 11 ]; }; then
  echo "Python 3.11 or higher is required. Found $PYTHON_VERSION"
  exit 1
fi
echo "✓ Python $PYTHON_VERSION detected."

# 2. Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    $PYTHON_CMD -m venv venv
else
    echo "✓ Virtual environment already exists."
fi

# Activate venv
source venv/bin/activate

# 3. Install requirements
echo "Installing Python dependencies from requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Install Playwright browsers
echo "Installing Playwright browsers..."
playwright install chromium

# 5. Create directories
echo "Creating necessary directories..."
mkdir -p data/tailored data/cover_letters logs database agents parsers generators

# 6. Initialize .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "! Action Required: Please fill out the .env file with your API keys and details."
else
    echo "✓ .env file already exists."
fi

# 7. Initialize Database (will create jobs.db)
echo "Initializing SQLite Database..."
python3 -c "from database.db import init_db; init_db()" || echo "Warning: Database init failed (might be fine if models aren't ready yet)"

echo "==========================================="
echo "Setup Complete!"
echo "==========================================="
echo "Next steps:"
echo "1. Edit the .env file and add your credentials (Anthropic API Key, Gmail App Password, etc.)."
echo "2. Place your base resume as a PDF in data/my_resume.pdf"
echo "3. Run the agent manually: python main.py"
echo "4. Or start the scheduler: python scheduler.py"
