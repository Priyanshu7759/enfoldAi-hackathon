# Deployment Guide

## Live Production Deployments
- **Frontend (Vercel)**: https://scam-intelligence-platform-eight.vercel.app/
- **Backend API (Render)**: https://scam-intelligence-platform-2xh4.onrender.com
- **Health Check**: https://scam-intelligence-platform-2xh4.onrender.com/api/health
- **OpenAPI / Swagger**: https://scam-intelligence-platform-2xh4.onrender.com/docs

## Production Runtime Notes

1. **Single-Worker Requirement (`--workers 1`)**: Investigation and case-file caches (`_INVESTIGATION_CACHE`, `_LOCAL_CASE_CACHE`, `_CASE_CACHE`) reside in FastAPI process memory. Run Uvicorn with `--workers 1` so follow-up `/api/case-file` and `/api/case-file/export/*` calls hit the same worker.
2. **Environment Variables**:
   - `ALLOWED_ORIGINS` (optional): Comma-separated origins appended to CORS allowlist (e.g., `https://your-frontend.vercel.app`).
   - `SERVE_FRONTEND` (optional): Set to `1` / `true` to serve the built `frontend/dist/` bundle directly from FastAPI on `/` (used by `Dockerfile`).
3. **Evaluation Isolation**: Operational containers and production deployments only require `backend/`, `data/`, and `frontend/dist/`. `evaluation/` is strictly for offline testing.

---

## Option 1: Docker (Single Container for Frontend + Backend)

```bash
docker build -t scam-intelligence-platform .
docker run -d -p 8000:8000 --name scam-intel scam-intelligence-platform
```
Open `http://localhost:8000` for the web UI and `http://localhost:8000/docs` for OpenAPI docs.

---

## Option 2: Ubuntu / EC2 VPS with Nginx + Systemd

1. Install Python `3.10+`, Node.js `18+`, and Nginx.
2. Clone the repository to `/opt/enfoldAi-hackathon`, create `.venv`, install `requirements.txt`, and build the frontend:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   cd frontend && npm ci && npm run build && cd ..
   ```
3. Run Uvicorn on `127.0.0.1:8000 --workers 1` via systemd.
4. Configure Nginx to serve `/opt/enfoldAi-hackathon/frontend/dist` on `/` and proxy `/api/` to `http://127.0.0.1:8000/api/`.

---

## Option 3: Render (Backend) + Vercel (Frontend)

1. **Backend (Render)**: Deploy using the included `render.yaml` (`pip install -r requirements.txt`, `uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1`).
2. **Frontend (Vercel)**: Deploy `frontend/` with build command `npm run build` and output directory `dist`. Add a `vercel.json` rewrite for `/api/:path*` to `https://<your-render-app>.onrender.com/api/:path*`, or set `ALLOWED_ORIGINS` on Render to your Vercel URL.
