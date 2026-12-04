#!/usr/bin/env bash
set -euo pipefail

echo "Starting Scam Intelligence & Investigation Platform..."

# Start backend API in background
uvicorn backend.main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

# Start frontend dev server
cd frontend
npm run dev -- --host 0.0.0.0 --port 5173 &
FRONTEND_PID=$!

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true" EXIT

wait $BACKEND_PID $FRONTEND_PID
