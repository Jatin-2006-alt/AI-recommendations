"""End-to-end ingest orchestration."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from restaurant_recommender.config import (
    DEFAULT_DB_PATH,
    DEFAULT_SNAPSHOT_VERSION,
    SNAPSHOTS_DIR,
)
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.loader import load_raw_dataframe
from restaurant_recommender.ingest.normalize import normalize_raw_frame
from restaurant_recommender.ingest.quality import build_quality_report
from restaurant_recommender.ingest.sqlite_writer import sample_query_italian, write_catalog

logger = logging.getLogger(__name__)


def run_ingest(
    *,
    snapshot_version: str = DEFAULT_SNAPSHOT_VERSION,
    db_path: Path | None = None,
    snapshots_dir: Path | None = None,
    force: bool = False,
    verify_city_like: str = "%Bangalore%",
) -> dict[str, Any]:
    """Load → normalize → cost bands → Parquet + quality report → SQLite."""
    db_path = Path(db_path or DEFAULT_DB_PATH)
    snapshots_dir = Path(snapshots_dir or SNAPSHOTS_DIR)
    version_dir = snapshots_dir / snapshot_version
    version_dir.mkdir(parents=True, exist_ok=True)

    raw = load_raw_dataframe()
    normalized = normalize_raw_frame(raw)
    catalog = assign_cost_bands(normalized)

    parquet_path = version_dir / "raw.parquet"
    # Persist list column as JSON-friendly lists via pyarrow
    catalog.to_parquet(parquet_path, index=False)
    logger.info("Wrote Parquet snapshot to %s", parquet_path)

    quality = build_quality_report(catalog, snapshot_version=snapshot_version)
    quality_path = version_dir / "quality_report.json"
    quality_path.write_text(json.dumps(quality, indent=2), encoding="utf-8")
    logger.info("Wrote quality report to %s", quality_path)

    db_stats = write_catalog(
        catalog,
        db_path,
        snapshot_version=snapshot_version,
        force=force,
        meta={
            "usable_pct": str(quality["usable_pct"]),
            "parquet_path": str(parquet_path),
        },
    )

    samples = sample_query_italian(db_path, city_like=verify_city_like, limit=10)

    result = {
        "snapshot_version": snapshot_version,
        "parquet_path": str(parquet_path),
        "quality_report_path": str(quality_path),
        "quality": quality,
        "db": db_stats,
        "sample_italian": samples,
    }

    if not quality["meets_usable_threshold"]:
        logger.warning(
            "Usable row percentage %.2f%% is below the 90%% target",
            quality["usable_pct"],
        )

    return result