#!/usr/bin/env python
"""
Export sorted, phase-differentiated reference data under data/phases/.

Creates machine-readable artifacts for demos, docs, and frontend dropdowns.
"""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.config import DEFAULT_DB_PATH, DEFAULT_SNAPSHOT_VERSION, SNAPSHOTS_DIR


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    out_root = ROOT / "data" / "phases"
    if out_root.exists():
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    repo = RestaurantRepository(DEFAULT_DB_PATH)
    cities = sorted(repo.list_cities())
    cuisines = sorted(repo.list_cuisines())
    neighborhoods: Counter[str] = Counter()
    bands: Counter[str] = Counter()
    restaurant_count = 0

    with repo.connect() as conn:
        restaurant_count = int(conn.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0])
        for row in conn.execute(
            "SELECT neighborhood, cost_band FROM restaurants WHERE usable = 1"
        ):
            if row["neighborhood"]:
                neighborhoods[str(row["neighborhood"])] += 1
            if row["cost_band"]:
                bands[str(row["cost_band"])] += 1
        meta = dict(conn.execute("SELECT key, value FROM dataset_meta").fetchall())

    snapshot = SNAPSHOTS_DIR / DEFAULT_SNAPSHOT_VERSION
    quality_src = snapshot / "quality_report.json"
    quality = json.loads(quality_src.read_text(encoding="utf-8")) if quality_src.exists() else {}

    # Phase 0 — project contracts / index
    _write_json(
        out_root / "phase_00_foundation" / "project_index.json",
        {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "project": "restaurant-recommender",
            "phases": [
                "00_foundation",
                "01_ingest_catalog",
                "02_retrieval",
                "03_llm_integration",
                "04_recommendation_engine",
                "05_ui",
                "06_hardening_deploy",
                "07_enhancements_backlog",
            ],
        },
    )

    # Phase 1 — sorted catalog reference
    phase1 = out_root / "phase_01_ingest_catalog"
    _write_json(phase1 / "cities_sorted.json", cities)
    _write_json(phase1 / "cuisines_sorted.json", cuisines)
    _write_json(
        phase1 / "neighborhoods_sorted.json",
        [
            {"neighborhood": name, "restaurant_count": count}
            for name, count in sorted(neighborhoods.items(), key=lambda x: (-x[1], x[0]))
        ],
    )
    _write_json(
        phase1 / "cost_bands_sorted.json",
        [{"band": band, "count": bands[band]} for band in ("low", "medium", "high") if band in bands],
    )
    _write_json(
        phase1 / "catalog_summary.json",
        {
            "snapshot_version": meta.get("snapshot_version", DEFAULT_SNAPSHOT_VERSION),
            "restaurants_total": restaurant_count,
            "cities_total": len(cities),
            "cuisines_total": len(cuisines),
            "dataset_meta": meta,
            "quality_report": quality,
        },
    )
    if quality_src.exists():
        shutil.copy2(quality_src, phase1 / "quality_report.json")

    # Phase 2 — retrieval defaults / fallback ladder
    _write_json(
        out_root / "phase_02_retrieval" / "retrieval_config.json",
        {
            "shortlist_k_default": 40,
            "score_weights": {
                "rating": 0.45,
                "votes": 0.25,
                "cuisine": 0.20,
                "keywords": 0.10,
            },
            "fallback_ladder": [
                "strict_filters",
                "widen_budget_bands",
                "relax_cuisine_all_to_any",
                "lower_min_rating_by_0_5_floor_3_0",
                "drop_cuisine_filter",
            ],
            "sample_queries": [
                {"city": "Bangalore", "budget": 500, "cuisines": ["Italian"], "min_rating": 4.0},
                {"city": "Bengaluru", "budget": 1200, "cuisines": ["Chinese"], "min_rating": 4.2},
                {"city": "Bangalore", "budget": 300, "cuisines": ["South Indian"], "min_rating": 3.8},
            ],
        },
    )

    # Phase 3 — prompt / LLM contract
    _write_json(
        out_root / "phase_03_llm_integration" / "llm_contract.json",
        {
            "provider": "google_gemini",
            "env_vars": [
                "GEMINI_API_KEY",
                "GEMINI_MODEL",
                "GEMINI_TEMPERATURE",
                "GEMINI_MAX_OUTPUT_TOKENS",
            ],
            "default_model": "gemini-3.8-flash",
            "response_schema": {
                "summary": "string",
                "rankings": [
                    {"restaurant_id": "int", "rank": "int", "explanation": "string"}
                ],
            },
            "grounding": "shortlist_ids_only",
        },
    )

    # Phase 4 — orchestrator response shape
    _write_json(
        out_root / "phase_04_recommendation_engine" / "response_contract.json",
        {
            "RecommendationResponse": [
                "request_id",
                "mode",
                "summary",
                "items",
                "warnings",
                "filters_applied",
                "empty",
                "empty_message",
                "cache_hit",
                "latency_ms",
                "model",
                "dataset_version",
                "shortlist_size",
                "token_estimate",
            ],
            "modes": ["gemini", "filter_only"],
            "cache": {"path": "data/llm_cache.db", "ttl_seconds_default": 86400},
        },
    )

    # Phase 5 — UI field map
    _write_json(
        out_root / "phase_05_ui" / "display_fields.json",
        {
            "required_fields": [
                "name",
                "cuisines_display",
                "rating",
                "estimated_cost_for_two",
                "explanation",
            ],
            "extra_fields": ["rank", "neighborhood", "summary", "url"],
            "ui_entry": "app/streamlit_app.py",
            "urls": {"ui": "http://localhost:8501", "api_docs": "http://127.0.0.1:8000/docs"},
        },
    )

    # Phase 6 — API surface
    _write_json(
        out_root / "phase_06_hardening_deploy" / "api_routes_sorted.json",
        {
            "routes": [
                {"method": "GET", "path": "/", "purpose": "service index"},
                {"method": "GET", "path": "/health", "purpose": "liveness"},
                {"method": "GET", "path": "/api/v1/meta/cities", "purpose": "city dropdown"},
                {"method": "GET", "path": "/api/v1/meta/cuisines", "purpose": "cuisine dropdown"},
                {"method": "POST", "path": "/api/v1/recommend", "purpose": "recommendations"},
            ],
            "deploy": ["docker compose up --build", "scripts/run_api.py", "scripts/run_ui.py"],
        },
    )

    # Phase 7 — backlog only
    _write_json(
        out_root / "phase_07_enhancements_backlog" / "backlog_sorted.json",
        {
            "items": [
                {"id": "E1", "title": "Semantic search (FAISS / hybrid retrieval)"},
                {"id": "E2", "title": "Personalization / click history re-rank"},
                {"id": "E3", "title": "Multi-city trip planning"},
                {"id": "E4", "title": "Cost control (small model rank, large model summary)"},
                {"id": "E5", "title": "Offline evaluation golden set + rubric"},
            ]
        },
    )

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "output_root": str(out_root.relative_to(ROOT)).replace("\\", "/"),
        "files": sorted(
            str(path.relative_to(ROOT)).replace("\\", "/")
            for path in out_root.rglob("*")
            if path.is_file()
        ),
    }
    _write_json(out_root / "MANIFEST.json", manifest)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
