#!/usr/bin/env python
"""CLI for Phase 4 recommendation orchestrator (backend)."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from restaurant_recommender.catalog.models import CuisineMatch, UserPreferences
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.services.recommend import RecommendationEngine


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recommend restaurants via Phase 4 orchestrator (Gemini + cache).",
    )
    parser.add_argument("--city", default="Bangalore")
    parser.add_argument(
        "--budget",
        type=int,
        default=500,
        help="Max cost for two in INR (also accepts legacy low/medium/high via API)",
    )
    parser.add_argument("--cuisine", action="append", default=[])
    parser.add_argument("--cuisine-match", choices=["any", "all"], default="any")
    parser.add_argument("--min-rating", type=float, default=4.0)
    parser.add_argument("--notes", default="")
    parser.add_argument("--top-n", type=int, default=5)
    parser.add_argument("--k", type=int, default=None)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument(
        "--retrieval-only",
        action="store_true",
        help="Skip Gemini and return filter-only rankings",
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    prefs = UserPreferences(
        city=args.city,
        budget=args.budget,
        cuisines=args.cuisine,
        cuisine_match=CuisineMatch(args.cuisine_match),
        min_rating=args.min_rating,
        additional_notes=args.notes,
        top_n=args.top_n,
        shortlist_k=args.k,
    )
    engine = RecommendationEngine(
        repository=RestaurantRepository(args.db) if args.db else None,
        db_path=args.db,
        retrieval_only=args.retrieval_only,
    )
    result = engine.recommend(prefs)
    print(json.dumps(result.model_dump(), indent=2, ensure_ascii=False))
    return 1 if result.empty else 0


if __name__ == "__main__":
    raise SystemExit(main())
