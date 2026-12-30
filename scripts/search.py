#!/usr/bin/env python
"""CLI demo for Phase 2 deterministic retrieval."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from restaurant_recommender.catalog.models import CuisineMatch, UserPreferences
from restaurant_recommender.catalog.repository import RestaurantRepository


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Search the restaurant catalog (Phase 2).")
    parser.add_argument("--city", default="Bangalore")
    parser.add_argument(
        "--budget",
        type=int,
        default=500,
        help="Max cost for two in INR",
    )
    parser.add_argument("--cuisine", action="append", default=[], help="Repeatable cuisine filter")
    parser.add_argument("--cuisine-match", choices=["any", "all"], default="any")
    parser.add_argument("--min-rating", type=float, default=0.0)
    parser.add_argument("--notes", default="")
    parser.add_argument("--k", type=int, default=None, help="Shortlist size")
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args(argv)

    prefs = UserPreferences(
        city=args.city,
        budget=args.budget,
        cuisines=args.cuisine,
        cuisine_match=CuisineMatch(args.cuisine_match),
        min_rating=args.min_rating,
        additional_notes=args.notes,
        shortlist_k=args.k,
    )
    result = RestaurantRepository(args.db).search_detailed(prefs)
    payload = result.model_dump()
    print(json.dumps(payload, indent=2))
    return 1 if result.empty else 0


if __name__ == "__main__":
    raise SystemExit(main())