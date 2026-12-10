#!/bin/bash
set -e

echo "=== UVic Co-op Bot Setup ==="

# Backend
echo ""
echo "1. Setting up Python backend..."
cd backend
# Python 3.14 lacks greenlet wheels; use 3.11
python3.11 -m venv .venv
source .venv/bin/activate
pip install -q -r requirements.txt
playwright install chromium
echo "   Backend ready."

# Frontend
echo ""
echo "2. Setting up React frontend..."
cd ../frontend
npm install --silent
echo "   Frontend ready."

cd ..

# Ollama
echo ""
echo "3. Checking Ollama..."
if ! command -v ollama &> /dev/null; then
  echo "   Ollama not found. Install it from https://ollama.ai then run:"
  echo "   ollama pull llama3.2:3b"
else
  echo "   Ollama found. Pulling llama3.2:3b model (may take a few minutes)..."
  ollama pull llama3.2:3b
  echo "   Model ready."
fi

echo ""
echo "=== Setup complete ==="
echo ""
echo "To start the app, run two terminals:"
echo "  Terminal 1:  cd backend && source .venv/bin/activate && uvicorn main:app --reload"
echo "  Terminal 2:  cd frontend && npm run dev"
echo ""
echo "Then open http://localhost:3000"
