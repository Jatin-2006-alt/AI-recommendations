# Phase index — Restaurant Recommender (Zest)

Sorted status of architecture phases, code ownership, and data artifacts.

| Phase | Status | Code / entrypoints | Sorted data |
|-------|--------|--------------------|-------------|
| **0 Foundation** | Done | `pyproject.toml`, `src/restaurant_recommender/config.py`, `.env.example` | `data/phases/phase_00_foundation/` |
| **1 Ingest & catalog** | Done | `scripts/ingest.py`, `src/.../ingest/` | `data/phases/phase_01_ingest_catalog/` |
| **2 Retrieval** | Done | `src/.../retrieval/`, `scripts/search.py` | `data/phases/phase_02_retrieval/` |
| **3 LLM integration** | Done | `src/.../llm/`, Gemini via `.env` | `data/phases/phase_03_llm_integration/` |
| **4 Recommendation engine** | Done | `src/.../services/recommend.py`, cache | `data/phases/phase_04_recommendation_engine/` |
| **5 UI** | Done | `web/` (Next.js), `app/streamlit_app.py` | `data/phases/phase_05_ui/` |
| **6 Hardening & deploy** | Done (MVP) | FastAPI + `docker-compose.yml` | `data/phases/phase_06_hardening_deploy/` |
| **7 Enhancements** | Backlog | — | `data/phases/phase_07_enhancements_backlog/` |

## Regenerate sorted phase data

```powershell
.\.venv\Scripts\python.exe scripts\export_phase_data.py
```

## Docs in this folder

| File | Purpose |
|------|---------|
| `PROBLEM_STATEMENT.md` | Original product brief |
| `ARCHITECTURE.md` | Full system architecture |
| `PHASE_INDEX.md` | This index |
| `phases/` | Per-phase notes |
| `EVAL_CHECKLIST.md` | Manual quality checklist |
| `RUNBOOK.md` | How to run API + UI + Docker |
| `IMPROVEMENTS.md` | UX / reliability change log |
| `design/` | Desktop HTML mockups for the Next.js UI |
