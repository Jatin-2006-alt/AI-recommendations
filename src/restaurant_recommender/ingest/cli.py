"""CLI entrypoint for dataset ingestion."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from restaurant_recommender.config import DEFAULT_DB_PATH, DEFAULT_SNAPSHOT_VERSION
from restaurant_recommender.ingest.pipeline import run_ingest


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ingest the Hugging Face Zomato dataset into Parquet + SQLite.",
    )
    parser.add_argument(
        "--version",
        default=DEFAULT_SNAPSHOT_VERSION,
        help=f"Snapshot version tag (default: {DEFAULT_SNAPSHOT_VERSION})",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"SQLite catalog path (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Drop and rebuild catalog tables before writing",
    )
    parser.add_argument(
        "--verify-city",
        default="%Bangalore%",
        help="SQL LIKE pattern for sample Italian verification query",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    result = run_ingest(
        snapshot_version=args.version,
        db_path=args.db,
        force=args.force,
        verify_city_like=args.verify_city,
    )

    summary = {
        "snapshot_version": result["snapshot_version"],
        "usable_pct": result["quality"]["usable_pct"],
        "meets_usable_threshold": result["quality"]["meets_usable_threshold"],
        "restaurants_total": result["db"]["restaurants_total"],
        "cuisines_total": result["db"]["cuisines_total"],
        "parquet_path": result["parquet_path"],
        "quality_report_path": result["quality_report_path"],
        "sample_italian_count": len(result["sample_italian"]),
        "sample_italian": result["sample_italian"][:5],
    }
    print(json.dumps(summary, indent=2))

    if not result["quality"]["meets_usable_threshold"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())