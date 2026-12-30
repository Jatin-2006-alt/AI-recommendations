# Phase 5 — Output display (UI)

**Status:** Complete  

**Entrypoints:**

- **Primary:** `web/` (Next.js) — `/preferences` → `/results`
- **Alternate:** `app/streamlit_app.py`, `scripts/run_ui.py`

Features:

- Fixed Bangalore city + locality chips / dropdown from catalog neighborhoods  
- Budget bands (web) or numeric max ₹ for two (Streamlit)  
- Cuisine multiselect **optional**, no default cuisine  
- Minimum rating slider (web) / slider (Streamlit)  
- Fetch `FETCH_TOP_N` (default 12); show 5 then **View more**  
- Cuisine-matched restaurant card images  
- Occasion presets + shareable preference URLs  
- Match-reason chips + AI/catalog mode badge  
- Sparse-results recovery actions (web) / dialog (Streamlit)  

- “Open on Zomato” when URL present  
- Food-focused blurbs when AI ranking degrades to filter-only  

**Mockups:** `docs/design/`  

**See also:** `docs/IMPROVEMENTS.md`  

**Sorted artifacts:** `data/phases/phase_05_ui/display_fields.json`
