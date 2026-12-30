from pathlib import Path

import pandas as pd

from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.quality import build_quality_report
from restaurant_recommender.ingest.sqlite_writer import sample_query_italian, write_catalog


def _sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "name": "Cheap Eats",
                "city": "Bangalore",
                "neighborhood": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "A, Bangalore",
                "rating": 4.0,
                "votes": 100,
                "cost_for_two": 200,
                "cuisines": ["Italian"],
                "rest_type": "Quick Bites",
                "online_order": 1,
                "book_table": 0,
                "url": "http://a",
                "dish_liked": None,
                "source_row_hash": "h1",
                "usable": True,
            },
            {
                "name": "Mid Place",
                "city": "Bangalore",
                "neighborhood": "Koramangala",
                "listed_in_city": "Koramangala 5th Block",
                "address": "B, Bangalore",
                "rating": 4.2,
                "votes": 200,
                "cost_for_two": 600,
                "cuisines": ["Italian", "Cafe"],
                "rest_type": "Cafe",
                "online_order": 1,
                "book_table": 1,
                "url": "http://b",
                "dish_liked": "Pasta",
                "source_row_hash": "h2",
                "usable": True,
            },
            {
                "name": "Fancy",
                "city": "Bangalore",
                "neighborhood": "MG Road",
                "listed_in_city": "MG Road",
                "address": "C, Bangalore",
                "rating": 4.5,
                "votes": 300,
                "cost_for_two": 2000,
                "cuisines": ["Chinese"],
                "rest_type": "Fine Dining",
                "online_order": 0,
                "book_table": 1,
                "url": "http://c",
                "dish_liked": None,
                "source_row_hash": "h3",
                "usable": True,
            },
        ]
    )


def test_assign_cost_bands_uses_percentiles():
    # Force global path by keeping city sample small vs default threshold
    framed = assign_cost_bands(_sample_frame(), min_city_rows=100)
    bands = set(framed["cost_band"].dropna().tolist())
    assert bands == {"low", "medium", "high"}
    assert framed.loc[framed["name"] == "Cheap Eats", "cost_band"].iloc[0] == "low"
    assert framed.loc[framed["name"] == "Fancy", "cost_band"].iloc[0] == "high"


def test_quality_report_usable_threshold():
    report = build_quality_report(_sample_frame(), snapshot_version="test")
    assert report["total_rows"] == 3
    assert report["usable_pct"] == 100.0
    assert report["meets_usable_threshold"] is True
    assert "Italian" in report["top_cuisines"]


def test_sqlite_write_idempotent(tmp_path: Path):
    db = tmp_path / "catalog.db"
    framed = assign_cost_bands(_sample_frame(), min_city_rows=1)

    first = write_catalog(framed, db, snapshot_version="vtest", force=True)
    second = write_catalog(framed, db, snapshot_version="vtest", force=False)

    assert first["restaurants_total"] == 3
    assert second["inserted"] == 0
    assert second["restaurants_total"] == 3

    samples = sample_query_italian(db, city_like="%Bangalore%")
    assert len(samples) >= 1
    assert any("Italian" in (row["cuisines"] or "") for row in samples)