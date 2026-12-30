# ZestTable web (Next.js)

Primary frontend for the restaurant recommender.

| Route | Source mockup |
|-------|----------------|
| `/preferences` | `docs/design/preferences_setup_desktop.html` |
| `/results` | `docs/design/recommended_restaurants_desktop.html` |

Talks to FastAPI on port **8000**.

## Setup

```powershell
cd web
copy .env.local.example .env.local
npm install
npm run dev
```

In another terminal:

```powershell
cd ..
.\.venv\Scripts\python.exe scripts\run_api.py
```

- Web: http://localhost:3000  
- API: http://127.0.0.1:8000  

## Stack

Next.js 15 (App Router) · TypeScript · Tailwind CSS · Mulish / Instrument Sans design tokens from the HTML mockups.
