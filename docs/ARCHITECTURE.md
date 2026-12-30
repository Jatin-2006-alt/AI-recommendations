# Phase-wise architecture: AI-powered restaurant recommendation (Zomato use case)

This plan follows the workflow in `PROBLEM_STATEMENT.md`: ingest data → capture preferences → filter and prompt → LLM rank/explain → display results.

---

## High-level system view

```mermaid
flowchart TB
    subgraph client ["Client"]
        UI["Web UI / CLI"]
    end

    subgraph app ["Application"]
        API["Recommendation API"]
        Prefs["Preference validation & normalization"]
        Filter["Deterministic filter & shortlist"]
        Prompt["Prompt builder"]
        Parser["LLM response parser & guardrails"]
    end

    subgraph data ["Data"]
        HF["Hugging Face dataset loader"]
        ETL["Clean, normalize, index"]
        Store[("Restaurant store\n(SQLite / Parquet / vector index)")]
    end

    subgraph ai ["AI"]
        LLM["Google Gemini LLM\n(API key from .env)"]
    end

    UI --> API
    API --> Prefs --> Filter
    Filter --> Store
    HF --> ETL --> Store
    Filter --> Prompt --> LLM --> Parser --> API
    API --> UI
```

**Design principle:** Use **rules + SQL filters** for location, **numeric budget (max cost for two)**, cuisine, and minimum rating; use the **LLM only on a fixed shortlist** (`SHORTLIST_K`, default 40) so answers stay grounded, cheaper, and faster.

**Catalog scope (current dump):** Bangalore only (~11.6k usable restaurants). The UI locks location to Bangalore (no city dropdown).

---

## Logical components

| Component | Responsibility |
|-----------|----------------|
| **Data ingestion service** | Load `ManikaSaini/zomato-restaurant-recommendation`, map columns, handle missing values |
| **Restaurant catalog** | Normalized tables: restaurants, cuisines (many-to-many), locations, cost bands |
| **Preference schema** | Structured input: city (default Bangalore), **budget as max ₹ cost for two**, cuisines[], min_rating, free-text extras, fixed `top_n` |
| **Retrieval / filter engine** | Hard filters (`cost_for_two <= budget`) + scoring (rating, votes, cuisine/keyword fit) |
| **Integration layer** | Build structured context block + system/user prompts (budget explained as INR max) |
| **Recommendation engine** | LLM ranks, explains; optional summary of top N (default 5) |
| **Presentation layer** | Streamlit cards: name, cuisine, rating, cost, AI explanation; sparse-result rating dialog |
| **Config & secrets** | Gemini API key + model name from `.env`; temperature, max tokens |

**Dataset:** [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation)

---

## Phase 0 — Foundation

**Goals:** Repo layout, stack, contracts, and non-functional targets.

**Deliverables**

- Monorepo or single service layout, e.g. `data/`, `src/`, `app/`, `tests/`, `docs/`
- **Preference contract** (Pydantic `UserPreferences`): `city` (default `Bangalore`), optional `locality` (neighborhood), **`budget: int` = max cost for two (INR)**, `cuisines[]`, `min_rating`, `additional_notes`, `top_n` (default 5), optional `shortlist_k`
- **Recommendation response contract:** `items[]` with `restaurant_id`, `rank`, `name`, `cuisine`, `rating`, `estimated_cost`, `explanation`, optional `summary`
- Environment: Python 3.11+, `.env` for Gemini credentials (see Phase 3)
- Decision log: UI = Streamlit; DB = SQLite; **LLM = Google Gemini**

**Architecture decisions**

- **MVP stack:** Python + FastAPI + Pandas/SQLite + Streamlit; **LLM = Google Gemini**
- **Budget model:** User enters a **numeric max cost for two** (not low/medium/high). Retrieval filters `cost_for_two <= budget`. Legacy string bands (`low`/`medium`/`high`) still coerce for older API clients.
- **City UX:** Dataset is Bangalore-only → UI shows fixed city text (no city dropdown).
- **Locality UX:** Dropdown of catalog neighborhoods (e.g. Jayanagar, Whitefield, Bellandur); optional “Anywhere in Bangalore”.
- **Shortlist size:** `SHORTLIST_K` default **20**; UI fetches up to `FETCH_TOP_N` (**12**), shows 5 then **View more**.
- **Sparse results:** UI opens a dialog offering to lower `min_rating` by 0.5 when matches are few.
- **Result chrome:** No Suggestions / Style / Ready-in metrics; no catalog-status status box.
- **Filter-only copy:** Human blurbs about cuisine / dishes / rating / cost (not “strong catalog match”).
- **LLM model:** Prefer available flash-lite (e.g. `gemini-3.5-flash-lite`); timeout ≥10s (default 45s); **no retry on 503**.
- **Secrets:** Gemini API key is stored only in `.env` (never committed); loaded via `python-dotenv`
- **Latency budget:** catalog filter &lt; 200 ms; Gemini capped by `GEMINI_TIMEOUT_MS`; UI upgrades AI after catalog when possible
- **Grounding rule:** LLM may only reference restaurants present in the shortlist payload
- **Change log:** `restaurant-recommender/docs/IMPROVEMENTS.md`

**Exit criteria:** Empty API boots; schemas documented; CI runs lint + unit tests.

---

## Phase 1 — Data ingestion & catalog

**Goals:** Reproducible dataset load and a queryable restaurant catalog.

**Tasks**

1. **Load from Hugging Face** (`datasets` library), cache locally (Parquet) for offline dev
2. **Field mapping:** name, city/location, cuisines (split strings), `cost_for_two`; optional **cost_band** (low/medium/high via percentiles) retained for analytics — **user prefs filter on numeric `cost_for_two`**
3. **Cleaning:** drop/fix invalid ratings, normalize city names, dedupe by name+location if needed
4. **Persist:** SQLite with indexes on `city`, `rating`, `cost_for_two`; cuisine join table
5. **Data quality report:** row counts, null rates, distinct cities/cuisines (current dump: **Bangalore only**)

**Component diagram**

```mermaid
flowchart LR
    HF["HF dataset"] --> Loader["Dataset loader"]
    Loader --> Clean["Normalizer"]
    Clean --> Parquet["Parquet snapshot"]
    Clean --> DB[("SQLite / DuckDB")]
```

**Exit criteria:** Script `ingest.py` is idempotent; ≥90% of rows usable for filter; sample queries by **Bangalore + Italian** return sensible sets (this HF dump has no Delhi rows).

---

## Phase 2 — Deterministic retrieval layer (pre-LLM)

**Goals:** Implement “filter and prepare relevant restaurant data” without the LLM.

**Tasks**

1. **Preference normalization:** alias cities (“Bengaluru” → “Bangalore”); `budget` is already INR max cost for two
2. **Hard filters:** city, optional locality (`neighborhood` or `listed_in_city`), cuisine (any/all), `rating >= min_rating`, **`cost_for_two <= budget`**
3. **Soft ranking:** weighted score — rating, vote count, match on extra keywords in name/cuisines/types
4. **Shortlist:** return top **K** (`SHORTLIST_K`, default 40) as JSON rows for the prompt
5. **Fallbacks:** widen max cost (~+25% / +₹150) → relax cuisine `all`→`any` → lower `min_rating` by 0.5 → drop cuisine → drop locality; suggest catalog cities if unknown city

**API (internal):** `RestaurantRepository.search(prefs) -> List[RestaurantCandidate]`

**Exit criteria:** Unit tests for filter combinations; p95 retrieval under target; empty-result messages are explicit.

---

## Phase 3 — Integration layer & prompt design (detailed)

**Goals:** Connect Phase 2 shortlists to **Google Gemini** so the LLM can **rank**, **explain**, and optionally **summarize** restaurants—matching Problem Statement § Integration Layer + § Recommendation Engine (rank / explain / summarize)—without inventing venues outside the shortlist.

### 3.1 Problem → component mapping

| Problem statement step | Phase 3 component |
|------------------------|-------------------|
| Filter & prepare relevant data | Reuse Phase 2 `RetrievalService` / `RestaurantRepository.search` |
| Pass structured results into an LLM prompt | `PromptBuilder` serializes prefs + candidates |
| Design a prompt that reasons and ranks | System + user templates with grounding rules |
| Rank restaurants | Gemini JSON `rankings[]` |
| Provide explanations | Per-item `explanation` |
| Optionally summarize | Top-level `summary` string |

### 3.2 LLM decision

| Item | Choice |
|------|--------|
| Provider | **Google Gemini** |
| SDK | `google-genai` (Google Gen AI SDK) |
| Auth | **`GEMINI_API_KEY` in `.env` only** (never commit; load via `python-dotenv`) |
| Model | `GEMINI_MODEL` in `.env` (default `gemini-3.8-flash`) |
| Response format | `response_mime_type=application/json` |
| Temperature | `GEMINI_TEMPERATURE` (default `0.3`) |
| Max output tokens | `GEMINI_MAX_OUTPUT_TOKENS` (default `2048`) |

**`.env` variables**

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.8-flash
GEMINI_TEMPERATURE=0.3
GEMINI_MAX_OUTPUT_TOKENS=2048
```

### 3.3 Component diagram

```mermaid
flowchart TB
    Prefs["UserPreferences"] --> IL["IntegrationLayer"]
    IL --> RET["RetrievalService\n(Phase 2 shortlist)"]
    RET --> PB["PromptBuilder"]
    PB --> SYS["System instruction\n(grounding + JSON schema)"]
    PB --> USR["User payload\n(prefs + candidates)"]
    SYS --> GC["GeminiClient"]
    USR --> GC
    ENV[".env\nGEMINI_API_KEY"] --> GC
    GC --> PARSE["ResponseParser"]
    PARSE --> VAL["ID guardrails\n+ rank repair"]
    VAL --> OUT["IntegrationResult\n(ranked + explanations + summary)"]
```

### 3.4 Module layout

```text
src/restaurant_recommender/llm/
├── __init__.py
├── prompts.py          # system + user templates, PromptBuilder
├── client.py           # GeminiClient (configure from .env)
├── parser.py           # JSON extract, validate, ID filter, retry helpers
└── integration.py      # IntegrationLayer.rank(prefs) end-to-end
```

### 3.5 Prompt contract

**System instruction (rules)**

1. You are a Zomato-style restaurant recommender.
2. Use **only** restaurants in the provided `candidates` list; never invent IDs or names.
3. Rank by fit to city, **max budget (INR cost for two)**, cuisines, min_rating, and `additional_notes`.
4. Treat `user_preferences.budget` as the maximum acceptable `cost_for_two` in INR.
5. Return **JSON only** matching the schema; no markdown fences.
6. Explanations: 1–2 sentences, specific, friendly, cite concrete attrs (rating, cost, cuisine, rest_type).
7. Include a short comparative `summary` of the top picks.

**User payload shape**

```json
{
  "task": "Rank and explain the best restaurants for this user.",
  "top_n": 5,
  "user_preferences": {
    "city": "Bangalore",
    "budget": 500,
    "budget_unit": "INR_cost_for_two_max",
    "cuisines": ["Italian"],
    "min_rating": 4.0,
    "additional_notes": "family-friendly, quick service"
  },
  "candidates": [
    {
      "id": 456,
      "name": "Roving Feast",
      "neighborhood": "Banashankari",
      "cuisines": ["Continental", "Italian"],
      "rating": 4.0,
      "votes": 1050,
      "cost_for_two": 450,
      "rest_type": "Quick Bites"
    }
  ]
}
```

**Required Gemini JSON schema**

```json
{
  "summary": "string",
  "rankings": [
    {
      "restaurant_id": 456,
      "rank": 1,
      "explanation": "string"
    }
  ]
}
```

Constraints: `rankings.length <= top_n`; each `restaurant_id` ∈ shortlist IDs; ranks unique starting at 1.

### 3.6 Runtime sequence

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller / CLI
    participant IL as IntegrationLayer
    participant R as RetrievalService
    participant P as PromptBuilder
    participant G as GeminiClient
    participant V as Parser
    participant E as .env

    C->>IL: rank(UserPreferences)
    IL->>R: search_detailed(prefs)
    alt shortlist empty
        IL-->>C: IntegrationResult(empty, warnings)
    else candidates present
        IL->>P: build(system, user JSON)
        E-->>G: GEMINI_API_KEY / MODEL
        IL->>G: generate(system, user)
        G-->>V: raw text
        alt invalid JSON
            IL->>G: retry once ("fix JSON only")
            G-->>V: raw text
        end
        V->>V: parse + drop unknown IDs + sort by rank
        V-->>IL: LLMRankingResponse
        IL->>IL: hydrate catalog fields for display
        IL-->>C: IntegrationResult(items, summary, warnings)
    end
```

### 3.7 Guardrails & error handling

| Failure | Behavior |
|---------|----------|
| Missing `GEMINI_API_KEY` | Raise `GeminiConfigError` with clear message to set `.env` |
| Empty Phase 2 shortlist | Return empty result; do **not** call Gemini |
| Malformed JSON | One retry with repair hint; then raise / degrade |
| Unknown `restaurant_id` | Drop item; backfill from retrieval order if under `top_n` |
| Duplicate ranks | Re-number by model order after filtering |
| API timeout / 5xx | Surface as `GeminiClientError`; caller may degrade in Phase 4/6 |

### 3.8 Output contract (`IntegrationResult`)

| Field | Source |
|-------|--------|
| `rank`, `name`, `cuisines_display`, `rating`, `estimated_cost_for_two` | Catalog hydrate |
| `explanation` | Gemini |
| `summary` | Gemini |
| `warnings` | Retrieval fallbacks + parser notes |
| `mode` | `gemini` |

### 3.9 Implementation tasks

1. Wire `GeminiClient` from `.env` (`GEMINI_API_KEY`, `GEMINI_MODEL`, temperature, max tokens)
2. Implement `PromptBuilder` (system + user JSON)
3. Implement parser with ID validation + single retry
4. Implement `IntegrationLayer.rank(prefs)` = retrieve → prompt → Gemini → parse → hydrate
5. CLI `scripts/recommend.py` for manual demo
6. Unit tests with **mocked** Gemini (no network in CI)

### 3.10 Exit criteria

- [ ] Detailed Phase 3 architecture documented (this section)
- [ ] ≥10 tests covering prompts, parser edge cases, mocked Gemini integration
- [ ] Explanations only reference shortlist IDs
- [ ] Live Gemini call works when `GEMINI_API_KEY` is present in `.env`
- [ ] Empty shortlist never hits the LLM

---

## Phase 4 — Recommendation engine

**Goals:** End-to-end rank + explain + optional summary.

**Tasks**

1. **Orchestrator:** `recommend(prefs) -> RecommendationResponse`
   - retrieve → prompt → LLM → merge LLM ranks with catalog fields for display
2. **Top-N policy:** default 5 recommendations; configurable
3. **Summary block:** one short paragraph comparing top picks (optional second LLM call or same call)
4. **Caching:** hash `(prefs_hash, dataset_version, shortlist_ids)` → cache LLM output (TTL) for demos
5. **Observability:** log prompt token estimate, latency, model id (no PII in logs)

**Exit criteria:** Integration test with real LLM (skipped in CI or nightly); manual eval checklist on 20 preference profiles.

---

## Phase 5 — Output display

**Goals:** User-friendly presentation of structured + AI fields.

**Options**

- **Fast MVP:** Streamlit — form for preferences, results as cards/table, loading state during LLM ✅ (`app/streamlit_app.py`, brand **Zest**)
- **Enhanced UI:** Next.js App Router under `restaurant-recommender/web/` (ZestTable) matching desktop HTML mockups → `/preferences` + `/results`, calling FastAPI ✅

**UI fields (per problem statement)**

- Restaurant name, cuisine, rating, estimated cost, AI explanation
- Plus: rank badge, session history, optional FastAPI/in-process toggle (advanced)

**UI product rules (current)**

- **Location:** fixed Bangalore city label + **locality dropdown** from catalog neighborhoods
- **Budget:** numeric max ₹ for two (default 500)
- **Cuisines:** optional (no pre-select; empty = any cuisine)
- **No Quick Start presets** — fetch up to `FETCH_TOP_N` (default 12); UI shows 5 first with **View more**
- **No Suggestions / Style / Ready-in metrics**; no catalog-matches status box
- **Sparse matches:** dialog offers including slightly lower ratings (`min_rating − 0.5`)
- **Zomato CTA:** high-contrast branded link button on each card
- **Degraded mode:** food-focused explanations without exposing “AI unavailable” chrome

**Exit criteria:** Demo flow from input to top 5 in one session; mobile-friendly layout if web. ✅

**Phase data:** `restaurant-recommender/data/phases/phase_05_ui/`

---

## Phase 6 — API hardening, testing & deployment

**Goals:** Reliable service suitable for submission or portfolio.

**Tasks**

- **REST API:** `POST /api/v1/recommend`, `GET /health`, `GET /meta/cities|cuisines|localities`, `GET /` index ✅
- **Validation:** 400 on bad input (Pydantic); graceful filter-only degrade when LLM down / missing key ✅
- **Tests:** repository, parser, API e2e with mock / filter-only ✅
- **Deploy:** Docker Compose (API + UI) ✅; runbook in `docs/RUNBOOK.md` ✅
- **Production hosts:** backend on **Streamlit**, frontend on **Vercel** (see [Deployment](#deployment))
- **Dataset refresh:** version tag on ingest artifact + `scripts/export_phase_data.py` ✅

**Exit criteria:** One-command `docker compose up`; degrade mode works without API key for filter-only demo. ✅ (MVP)

**Phase data:** `restaurant-recommender/data/phases/phase_06_hardening_deploy/`

---

## Phase 7 — Enhancements (post-MVP)

| Enhancement | Architecture impact |
|-------------|---------------------|
| Semantic search on reviews/dishes | Embedding index (e.g. FAISS) + hybrid retrieval before LLM |
| Personalization / history | User session store, re-rank with past clicks |
| Multi-city trip planning | Batch recommend per leg; LLM itinerary summary |
| Cost control | Smaller model for rank; larger only for summary; batch shortlist compression |
| Evaluation | Offline golden sets + LLM-judge or human rubric for explanation quality |

---

## Suggested directory layout

```text
restaurant-recommender/
├── data/
│   ├── phases/             # Sorted phase JSON artifacts
│   └── snapshots/          # Parquet per ingest version (local)
├── src/restaurant_recommender/
│   ├── ingest/             # HF load, clean, load DB
│   ├── catalog/            # models, repository
│   ├── retrieval/          # filters, scoring, fallbacks
│   ├── llm/                # prompts, client, parser
│   ├── services/           # recommendation engine + cache
│   └── api/                # FastAPI routes
├── app/                    # Streamlit UI + Cloud backend entry (`streamlit_backend.py`)
├── web/                    # Next.js UI (primary)
├── scripts/                # CLI entrypoints
├── tests/
├── docs/
│   ├── PROBLEM_STATEMENT.md
│   ├── ARCHITECTURE.md
│   └── design/             # HTML mockups
└── docker-compose.yml
```

---

## Phase timeline (indicative)

| Phase | Duration (solo) | Depends on |
|-------|-----------------|------------|
| 0 Foundation | 2–3 days | — |
| 1 Data ingestion | 3–5 days | 0 |
| 2 Retrieval | 3–4 days | 1 |
| 3 Integration / prompts | 3–5 days | 2 |
| 4 Engine orchestration | 2–3 days | 3 |
| 5 UI | 3–5 days | 4 (can start mock API in parallel) |
| 6 Hardening & deploy | 3–5 days | 4–5 |
| 7 Enhancements | ongoing | 6 |

---

## Deployment

Production is split across two hosts: the **Python recommendation backend on Streamlit**, and the **Next.js frontend on Vercel**. Local demos still use FastAPI (`:8000`), Next.js (`:3000`), Streamlit (`:8501`), or Docker Compose as described in `docs/RUNBOOK.md`.

```mermaid
flowchart LR
    Browser["Browser"] --> Vercel["Vercel\nNext.js frontend\nweb/"]
    Vercel -->|"NEXT_PUBLIC_API_BASE\n/api/v1/*"| StreamlitHost["Streamlit\nPython backend\ncatalog + retrieval + Gemini"]
    StreamlitHost --> Catalog[("SQLite catalog\ndata/catalog.db")]
    StreamlitHost --> Gemini["Google Gemini"]
    Secrets["Host secrets\nGEMINI_API_KEY"] --> StreamlitHost
```

### Host mapping

| Surface | Code | Host | Role |
|---------|------|------|------|
| **Frontend** | `web/` (Next.js App Router, ZestTable) | **Vercel** | Preferences + results UI; calls the recommendation API over HTTPS |
| **Backend** | Python package `src/restaurant_recommender/` + Streamlit runtime | **Streamlit** | Catalog lookup, filters, Gemini rank/explain, filter-only degrade |
| Catalog | `data/catalog.db` (built by `scripts/ingest.py`) | Streamlit host disk | Bangalore restaurant store used by retrieval |
| LLM | Gemini via `google-genai` | Streamlit host → Google | Ranking and explanations; key never shipped to Vercel |

The Streamlit process is the production backend: `app/streamlit_backend.py` loads host secrets, builds the SQLite catalog if needed, runs `RecommendationEngine`, and mounts FastAPI at `/api` so Vercel can call `/api/v1/*`. The Vercel app is a Next.js client; it does not hold `GEMINI_API_KEY` or the catalog.

### Request path (production)

1. User opens the Vercel URL (`/` → `/preferences` → `/results`).
2. The browser calls `NEXT_PUBLIC_API_BASE` for `GET /api/v1/meta/localities`, `GET /api/v1/meta/cuisines`, and `POST /api/v1/recommend`.
3. The Streamlit-hosted backend validates preferences, shortlists from SQLite, optionally calls Gemini, and returns ranked cards.
4. If Gemini is missing or times out, the backend returns filter-only results (same degrade path as local).

### Frontend — Vercel

| Setting | Value |
|---------|--------|
| Project root | `restaurant-recommender/web` |
| Framework | Next.js 15 |
| Build | `npm run build` |
| Output | Next.js default (Vercel) |
| Public env | `NEXT_PUBLIC_API_BASE=https://<app>.streamlit.app` |

`NEXT_PUBLIC_API_BASE` is baked in at build time (`web/src/lib/api.ts`). Point it at the public Streamlit origin, with no trailing slash. The frontend already calls `/api/v1/...` on that origin. Do not put Gemini keys in Vercel env.

### Backend — Streamlit

| Setting | Value |
|---------|--------|
| App entry | `app/streamlit_backend.py` (`streamlit run`) |
| Python | 3.12 (`runtime.txt`) |
| Dependencies | `requirements.txt` (`streamlit>=1.65` for `st.App` route mounts) |
| Secrets | Streamlit Cloud secrets: `GEMINI_API_KEY`, optional Gemini knobs, optional `HF_TOKEN`, optional `CORS_ORIGINS` |
| Data env | `DATABASE_PATH`, `CACHE_DB_PATH`, `SHORTLIST_K`, `FETCH_TOP_N`, `DEFAULT_CITY=Bangalore` |
| Catalog | First boot runs ingest if `data/catalog.db` is missing (`catalog.db` is gitignored) |
| Public API | `GET /api/health`, `GET /api/v1/meta/*`, `POST /api/v1/recommend`, OpenAPI at `/api/docs` |

Streamlit Community Cloud runs `app/streamlit_backend.py`. The same process serves the Streamlit UI at `/` and the FastAPI backend at `/api`, which is the origin Vercel stores in `NEXT_PUBLIC_API_BASE`. Set `CORS_ORIGINS` to the Vercel URL in production.

### Secrets and data

- `GEMINI_API_KEY` lives only on the Streamlit backend host (and local `.env`). Never commit it; never expose it as `NEXT_PUBLIC_*`.
- Vercel only needs the public API base URL.
- Rebuild the catalog on the backend host after ingest; the frontend has no copy of `catalog.db`.
- LLM cache (`data/llm_cache.db`) stays on the backend host.

### Environment split

| Environment | Frontend | Backend |
|-------------|----------|---------|
| Local | Next.js `:3000` with `NEXT_PUBLIC_API_BASE=http://127.0.0.1:8000` | FastAPI `:8000`; optional Streamlit `:8501` |
| Docker Compose | Streamlit UI `:8501` | FastAPI `:8000` |
| Production | **Vercel** | **Streamlit** |

### Deploy checklist

- [ ] Streamlit Cloud main file is `app/streamlit_backend.py`
- [ ] Streamlit secrets include `GEMINI_API_KEY` (or accept filter-only mode)
- [ ] First boot finishes catalog ingest (`GET /api/health` reports `database_present: true`)
- [ ] Streamlit backend is reachable over HTTPS (`POST /api/v1/recommend`)
- [ ] Vercel project root is `web/`; `NEXT_PUBLIC_API_BASE` set to the Streamlit origin
- [ ] Optional: `CORS_ORIGINS` set to the Vercel URL
- [ ] Smoke: Vercel `/preferences` loads localities; a recommend call returns Bangalore cards
- [ ] Confirm Gemini key is absent from the Vercel build and browser bundle

---

## Risk mitigations

- **Hallucinated restaurants:** Shortlist-only prompts + JSON schema + ID validation
- **Sparse data in a city:** Widen numeric budget → relax cuisine/rating → UI dialog for lower rating; honest “no exact match” copy
- **LLM cost/latency:** Smaller `SHORTLIST_K` (20) + `FETCH_TOP_N` (12), 8s Gemini timeout, **no retry on 503**, UI shows catalog matches first then upgrades AI rankings, cache, filter-only degrade
- **Messy HF schema:** Early column profiling in Phase 1; adapter layer for renames
- **Single-city dump:** Do not expose multi-city UI until ingest covers more metros