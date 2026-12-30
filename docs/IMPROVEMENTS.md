# Product & engineering improvements

Change log for Zest / restaurant-recommender (UX, retrieval, reliability).

---

## Completed product tickets

- **Occasion presets** (date night, family, quick solo, team lunch, celebration)
- **Shareable preference URLs** on results (`?budget=&cuisines=&rating=…`)
- **Match-reason chips** on cards (cuisine / budget / rating / notes)
- **Sparse-result recovery** (lower rating, raise budget, clear locality)
- **AI vs catalog ranked** mode badge on results
- Notes → searchable tags (family, outdoor, veg, celebration, …) with stronger keyword weight
- Fixed city to Bangalore (no multi-city dropdown)
- Numeric budget (₹ for two) instead of low/medium/high bands
- Removed Quick Start presets and “how many restaurants” control
- Sparse-results dialog to include slightly lower ratings
- No Italian pre-selected; cuisine optional
- Locality dropdown/chips from catalog neighborhoods
- High-contrast “Open on Zomato” control
- View more beyond the first 5 results
- Faster path: smaller shortlist, Gemini timeout, progressive catalog→AI
- Model fallback when flash variants are overloaded
- Food-focused filter-only explanations (no catalog-status chrome)

---

## Preference & retrieval

| Change | Where |
|--------|--------|
| City fixed to **Bangalore** | `app/streamlit_app.py`, `web/`, `config.DEFAULT_CITY` |
| **Locality** from catalog neighborhoods + “Anywhere in Bangalore” | `UserPreferences.locality`, `repository.list_localities`, `GET /api/v1/meta/localities` |
| **Budget** = max ₹ cost for two; filter `cost_for_two <= budget` | `catalog/models.py`, `retrieval/filters.py`, Gemini prompts |
| Budget fallback widens max cost (~+25% / +₹150) | `retrieval/filters.widen_budget` |
| **Cuisine optional** (empty = any) | UI + retrieval |
| Locality fallback drops neighborhood when sparse | `retrieval/service.py` |

---

## UI / presentation

| Change | Where |
|--------|--------|
| Primary UI: Next.js ZestTable (`web/`) | `/preferences`, `/results` |
| Streamlit MVP kept as alternate | `app/streamlit_app.py` |
| Show 5 results, **View more** (+5); fetch up to `FETCH_TOP_N` | `config.FETCH_TOP_N` |
| Sparse-results **dialog** to lower min rating by 0.5 | Streamlit `@st.dialog`; prefs slider in Next.js |
| Cuisine-matched card images (catalog has no photos) | `web/src/lib/restaurant-images.ts` |
| Minimum rating scale on preferences | `web/src/app/preferences/page.tsx` |

---

## LLM / latency / reliability

| Change | Where |
|--------|--------|
| Default model via `.env` (e.g. `gemini-3.5-flash-lite`) | `.env.example` |
| `SHORTLIST_K=20`, `FETCH_TOP_N=12`, leaner candidate JSON | `config.py`, `llm/prompts.py` |
| `GEMINI_TIMEOUT_MS` ≥ 10s (default 45s) | `config.py`, `llm/client.py` |
| No Gemini retry on 503/timeout; retry only for bad JSON | `llm/integration.py` |
| Progressive catalog → AI when available | Streamlit progressive path / API engine |

---

## API / contracts

| Change | Where |
|--------|--------|
| `UserPreferences.budget: int`, optional `locality` | `catalog/models.py` |
| `top_n` max raised to 40 | `catalog/models.py` |
| Meta: `GET /api/v1/meta/localities?city=` | `api/routes/meta.py` |
| Cache key includes locality + numeric budget | `services/cache.py` |

---

## Secrets

- Real `GEMINI_API_KEY` only in **`.env`** (gitignored).
- Never commit `.env` or `web/.env.local`; use the `*.example` templates.

## How to run

See [RUNBOOK.md](RUNBOOK.md) and the root [README.md](../README.md).
