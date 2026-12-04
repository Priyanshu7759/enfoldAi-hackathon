#!/usr/bin/env bash
set -euo pipefail

# Single-command startup skeleton for Scam Intelligence & Investigation Platform
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "[1/3] Starting FastAPI backend on http://127.0.0.1:8000 ..."
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload &
BACKEND_PID=$!

cleanup() {
  echo "Shutting down services..."
  kill "$BACKEND_PID" 2>/dev/null || true
}
trap cleanup EXIT

if [ -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "[2/3] Starting Vite frontend on http://127.0.0.1:5173 ..."
  (cd "$ROOT_DIR/frontend" && npm run dev)
else
  echo "[2/3] frontend/node_modules not installed yet; running backend only."
  wait "$BACKEND_PID"
fi
