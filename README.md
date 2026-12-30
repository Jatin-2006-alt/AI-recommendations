# Zest — AI Restaurant Recommender

Hybrid recommender for Bangalore restaurants (Zomato dump): deterministic catalog filters + Gemini ranking/explanations.

| Layer | Stack | Port |
|-------|--------|------|
| API | FastAPI | `8000` |
| Web UI | Next.js (ZestTable) | `3000` |
| Streamlit backend + UI | Streamlit (`st.App` + FastAPI `/api`) | `8501` |

Production: Next.js on **Vercel**, Python backend on **Streamlit Community Cloud** (`app/streamlit_backend.py`).

## Quick start

```powershell
cd restaurant-recommender

# Python deps (uv or your preferred installer)
.\.tools\uv.exe sync --extra dev
# copy .env.example → .env and set GEMINI_API_KEY

# Terminal A — API
.\.venv\Scripts\python.exe scripts\run_api.py

# Terminal B — web UI
cd web
copy .env.local.example .env.local
npm install
npm run dev
```

- Preferences → results: http://localhost:3000  
- API / OpenAPI: http://127.0.0.1:8000/docs  

Optional Streamlit backend/UI: `.\.venv\Scripts\python.exe scripts\run_ui.py` → http://localhost:8501 (API at `/api/v1/...`)  

Docker: `docker compose up --build` (see `docs/RUNBOOK.md`).

## Repository layout

```
restaurant-recommender/
├── README.md
├── pyproject.toml          # Python package + deps
├── Dockerfile / docker-compose.yml
├── .env.example            # API / Gemini knobs (no secrets)
├── app/                    # Streamlit UI
├── src/restaurant_recommender/
│   ├── api/                # FastAPI routes
│   ├── catalog/            # Models + SQLite repository
│   ├── ingest/             # HF → Parquet → SQLite
│   ├── retrieval/          # Filters + shortlist
│   ├── llm/                # Gemini client + prompts
│   └── services/           # Recommendation engine + cache
├── scripts/                # CLI entrypoints (ingest, search, recommend, run_*)
├── tests/
├── web/                    # Next.js frontend
├── data/
│   ├── .gitkeep
│   └── phases/             # Sorted phase artifacts (JSON)
└── docs/
    ├── PROBLEM_STATEMENT.md
    ├── ARCHITECTURE.md
    ├── RUNBOOK.md
    ├── PHASE_INDEX.md
    ├── EVAL_CHECKLIST.md
    ├── IMPROVEMENTS.md
    ├── design/             # Desktop HTML mockups
    └── phases/             # Per-phase notes
```

Local-only (gitignored): `.venv/`, `.tools/`, `.env`, `data/catalog.db`, `data/snapshots/`, `web/node_modules/`, `web/.next/`.

## Docs map

| Doc | Purpose |
|-----|---------|
| [docs/PROBLEM_STATEMENT.md](docs/PROBLEM_STATEMENT.md) | Product brief |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Full phase architecture |
| [docs/PHASE_INDEX.md](docs/PHASE_INDEX.md) | Phase status + code ownership |
| [docs/RUNBOOK.md](docs/RUNBOOK.md) | Run / ingest / Docker |
| [docs/EVAL_CHECKLIST.md](docs/EVAL_CHECKLIST.md) | Manual quality checks |
| [docs/IMPROVEMENTS.md](docs/IMPROVEMENTS.md) | UX & reliability change log |
| [docs/design/](docs/design/) | UI mockups that inspired `web/` |

## Common commands

```powershell
# Rebuild catalog from Hugging Face dump
.\.venv\Scripts\python.exe scripts\ingest.py --force -v

# Retrieval-only search
.\.venv\Scripts\python.exe scripts\search.py --city Bangalore --budget 500 --cuisine Italian --min-rating 4.0

# End-to-end recommend (Gemini when configured)
.\.venv\Scripts\python.exe scripts\recommend.py --city Bangalore --budget 500 --cuisine Italian --top-n 5

# Tests
.\.venv\Scripts\python.exe -m pytest -q

# Refresh sorted phase JSON under data/phases/
.\.venv\Scripts\python.exe scripts\export_phase_data.py
```

## Dataset notes

Source: [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation) (~51.7k rows).

- Raw `listed_in(city)` is a **Bangalore area**, not a metro city.
- Ingest derives metro `city` from the address (Bangalore-only dump), keeps `location` as `neighborhood`.
- Duplicates collapse on `(name, city, neighborhood)` keeping the highest-vote row.
- Use **Bangalore** in examples (not Delhi).

## Secrets

Never commit `.env` or `web/.env.local`. Copy from `.env.example` / `web/.env.local.example` and set `GEMINI_API_KEY`.
