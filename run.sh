#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "Starting Scam Intelligence & Investigation Platform..."

PYTHON_BIN=""
if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
elif [ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]; then
  PYTHON_BIN="$ROOT_DIR/.venv/Scripts/python.exe"
else
  # Prefer an existing Python interpreter that already has backend dependencies installed.
  for candidate in python python3; do
    SYS_PY="$(command -v "$candidate" 2>/dev/null || true)"
    if [ -n "$SYS_PY" ] && "$SYS_PY" -c "import uvicorn, fastapi, networkx, reportlab, matplotlib" >/dev/null 2>&1; then
      PYTHON_BIN="$SYS_PY"
      break
    fi
  done

  if [ -z "$PYTHON_BIN" ]; then
    SYS_PY="$(command -v python 2>/dev/null || command -v python3 2>/dev/null || true)"
    if [ -z "$SYS_PY" ]; then
      echo "Error: Python 3.10+ is required." >&2
      exit 1
    fi
    echo "[Setup] Creating .venv and installing requirements.txt..."
    "$SYS_PY" -m venv "$ROOT_DIR/.venv"
    if [ -x "$ROOT_DIR/.venv/bin/python" ]; then
      PYTHON_BIN="$ROOT_DIR/.venv/bin/python"
    else
      PYTHON_BIN="$ROOT_DIR/.venv/Scripts/python.exe"
    fi
    "$PYTHON_BIN" -m pip install -r "$ROOT_DIR/requirements.txt"
  fi
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "[Setup] Installing frontend dependencies via npm ci..."
  (cd "$ROOT_DIR/frontend" && npm ci --no-audit --no-fund)
fi

echo "[1/2] Starting FastAPI backend on http://127.0.0.1:8000 ..."
"$PYTHON_BIN" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

echo "[2/2] Starting Vite frontend on http://127.0.0.1:5173 ..."
(cd "$ROOT_DIR/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) &
FRONTEND_PID=$!

cleanup() {
  echo "Shutting down services..."
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

wait "$BACKEND_PID" "$FRONTEND_PID"
