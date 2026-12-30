# Runbook

## Local (recommended for demos)

```powershell
cd restaurant-recommender
.\.tools\uv.exe sync --extra dev
# Copy .env.example → .env and set GEMINI_API_KEY
# Suggested model: GEMINI_MODEL=gemini-3.5-flash-lite
```

### Terminal A — API

```powershell
.\.venv\Scripts\python.exe scripts\run_api.py
```

- API: http://127.0.0.1:8000  
- OpenAPI: http://127.0.0.1:8000/docs  

### Terminal B — Next.js UI (primary)

```powershell
cd web
copy .env.local.example .env.local
npm install
npm run dev
```

- Web: http://localhost:3000 (`/preferences` → `/results`)

### Optional — Streamlit UI

```powershell
.\.venv\Scripts\python.exe scripts\run_ui.py
```

- Streamlit: http://localhost:8501  
- Same process also serves the API at http://localhost:8501/api/v1/recommend  
- Health: http://localhost:8501/api/health  
- Use **Advanced settings → Use separate API server** to hit FastAPI over HTTP.

## Streamlit Community Cloud (production backend)

1. Push `restaurant-recommender/` and set the main file to `app/streamlit_backend.py`.
2. Python 3.12 (`runtime.txt`); dependencies from `requirements.txt`.
3. In **Secrets**, paste values from `.streamlit/secrets.toml.example` and set `GEMINI_API_KEY`.
4. Confirm `data/catalog.db` is in the GitHub repo (Streamlit Cloud has no local catalog otherwise).
5. Confirm `https://<app>.streamlit.app/api/health` and `POST /api/v1/recommend`.
6. Point the Vercel app at that origin with `NEXT_PUBLIC_API_BASE=https://<app>.streamlit.app`.

## Docker

Requires Docker Desktop. `.env` may omit `GEMINI_API_KEY` (filter-only mode still works).

```powershell
docker compose up --build
```

## Ingest / rebuild catalog

```powershell
.\.venv\Scripts\python.exe scripts\ingest.py --force
.\.venv\Scripts\python.exe scripts\export_phase_data.py
```

## Smoke / eval

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\live_gemini_smoke.py   # needs GEMINI_API_KEY
```

Manual scenarios: `docs/EVAL_CHECKLIST.md`. Change log: `docs/IMPROVEMENTS.md`.
