"""Build a data-quality report for an ingested snapshot."""

from __future__ import annotations

from typing import Any

import pandas as pd


def build_quality_report(frame: pd.DataFrame, *, snapshot_version: str) -> dict[str, Any]:
    total = len(frame)
    usable = int(frame["usable"].sum()) if "usable" in frame.columns else total
    usable_pct = round((usable / total) * 100, 2) if total else 0.0

    def null_rate(column: str) -> float:
        if column not in frame.columns:
            return 100.0
        return round(float(frame[column].isna().mean() * 100), 2)

    cuisine_counts: dict[str, int] = {}
    if "cuisines" in frame.columns:
        for values in frame["cuisines"]:
            if not isinstance(values, (list, tuple)):
                continue
            for cuisine in values:
                cuisine_counts[cuisine] = cuisine_counts.get(cuisine, 0) + 1

    top_cuisines = dict(
        sorted(cuisine_counts.items(), key=lambda item: item[1], reverse=True)[:20]
    )
    top_cities = (
        frame["city"].value_counts(dropna=True).head(20).astype(int).to_dict()
        if "city" in frame.columns
        else {}
    )
    cost_bands = (
        frame["cost_band"].value_counts(dropna=False).astype(int).to_dict()
        if "cost_band" in frame.columns
        else {}
    )

    return {
        "snapshot_version": snapshot_version,
        "total_rows": total,
        "usable_rows": usable,
        "usable_pct": usable_pct,
        "distinct_cities": int(frame["city"].nunique(dropna=True)) if "city" in frame.columns else 0,
        "distinct_cuisines": len(cuisine_counts),
        "null_rates_pct": {
            "city": null_rate("city"),
            "rating": null_rate("rating"),
            "cost_for_two": null_rate("cost_for_two"),
            "cost_band": null_rate("cost_band"),
            "neighborhood": null_rate("neighborhood"),
        },
        "top_cities": top_cities,
        "top_cuisines": top_cuisines,
        "cost_band_distribution": {str(k): int(v) for k, v in cost_bands.items()},
        "meets_usable_threshold": usable_pct >= 90.0,
    }