# Manual evaluation checklist (Phase 4 exit criteria)

Use the UI or `POST /api/v1/recommend`. Mark Pass/Fail.

| # | Preference profile | Expect | Pass? |
|---|--------------------|--------|-------|
| 1 | Bangalore · ₹500 · Italian · min 4.0 · family-friendly | Italian/pizza-ish picks; explanations mention family or casual | |
| 2 | Bengaluru · ₹1200 · Chinese · min 4.2 | Alias → Bangalore; higher cost / high rating Chinese | |
| 3 | Bangalore · ₹300 · South Indian · quick service | Cheaper quick bites; notes reflected | |
| 4 | Bangalore · ₹500 · Cafe · casual | Cafe list; summary compares top picks | |
| 5 | Delhi · any | Empty city message + suggested Bangalore | |
| 6 | Italian + Chinese · match **all** | Only places tagged with both (or fallback warning) | |
| 7 | min_rating 4.8 · ₹500 · Italian | Sparse → warnings and/or lower-rating dialog works | |
| 8 | Same request twice | Second call `cache_hit=true` (Gemini mode) | |
| 9 | `RETRIEVAL_ONLY=1` or no API key | `mode=filter_only`, still returns top-N | |
| 10 | FastAPI from UI | Same shape as in-process; request_id present | |

### Quality rubric (1–5)

For each Pass profile, score explanations:

1. Grounded (only real shortlist restaurants)  
2. Mentions preference signals (budget/cuisine/notes)  
3. Concise (1–2 sentences)  
4. Useful comparison in `summary`  
