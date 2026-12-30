"""Assign low/medium/high cost bands using city percentiles."""

from __future__ import annotations

import logging

import pandas as pd

from restaurant_recommender.config import MIN_CITY_ROWS_FOR_BANDS

logger = logging.getLogger(__name__)


def _percentile_thresholds(costs: pd.Series) -> tuple[float, float] | None:
    clean = costs.dropna()
    if clean.empty:
        return None
    low = float(clean.quantile(1 / 3))
    high = float(clean.quantile(2 / 3))
    return low, high


def assign_cost_bands(
    frame: pd.DataFrame,
    min_city_rows: int = MIN_CITY_ROWS_FOR_BANDS,
) -> pd.DataFrame:
    """Add `cost_band` using per-city terciles; fall back to global when sparse."""
    out = frame.copy()
    out["cost_band"] = pd.NA

    global_thresholds = _percentile_thresholds(out["cost_for_two"])
    if global_thresholds is None:
        logger.warning("No valid costs available; cost_band left null")
        return out

    global_low, global_high = global_thresholds
    city_thresholds: dict[str, tuple[float, float]] = {}

    for city, group in out.groupby("city", dropna=False):
        if city is None or (isinstance(city, float) and pd.isna(city)):
            continue
        thresholds = _percentile_thresholds(group["cost_for_two"])
        if thresholds is None or len(group.dropna(subset=["cost_for_two"])) < min_city_rows:
            continue
        city_thresholds[str(city)] = thresholds

    def band_for_row(row: pd.Series) -> str | None:
        cost = row["cost_for_two"]
        if pd.isna(cost):
            return None
        city = row["city"]
        low, high = city_thresholds.get(str(city), (global_low, global_high))
        if cost <= low:
            return "low"
        if cost <= high:
            return "medium"
        return "high"

    out["cost_band"] = out.apply(band_for_row, axis=1)
    counts = out["cost_band"].value_counts(dropna=False).to_dict()
    logger.info("Cost band distribution: %s", counts)
    return out