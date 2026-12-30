from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from restaurant_recommender.api.deps import get_engine, get_repository
from restaurant_recommender.api.main import create_app
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.sqlite_writer import write_catalog
from restaurant_recommender.services.cache import RecommendationCache
from restaurant_recommender.services.recommend import RecommendationEngine


def _seed_db(tmp_path: Path) -> Path:
    frame = pd.DataFrame(
        [
            {
                "name": "API Italian",
                "city": "Bangalore",
                "neighborhood": "HSR",
                "listed_in_city": "HSR",
                "address": "HSR, Bangalore",
                "rating": 4.4,
                "votes": 220,
                "cost_for_two": 600,
                "cuisines": ["Italian"],
                "rest_type": "Casual Dining",
                "online_order": 1,
                "book_table": 0,
                "url": "http://api",
                "dish_liked": None,
                "source_row_hash": "a1",
                "usable": True,
            }
        ]
    )
    framed = assign_cost_bands(frame, min_city_rows=1)
    db = tmp_path / "catalog.db"
    write_catalog(framed, db, snapshot_version="vapi", force=True)
    return db


def test_health_and_meta_and_recommend(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    engine = RecommendationEngine(
        repository=repo,
        cache=RecommendationCache(tmp_path / "cache.db"),
        retrieval_only=True,
    )
    app = create_app()
    app.dependency_overrides[get_repository] = lambda: repo
    app.dependency_overrides[get_engine] = lambda: engine

    client = TestClient(app)
    root = client.get("/")
    assert root.status_code == 200
    assert "endpoints" in root.json()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database_present"] is True

    cities = client.get("/api/v1/meta/cities")
    assert cities.status_code == 200
    assert "Bangalore" in cities.json()["cities"]

    cuisines = client.get("/api/v1/meta/cuisines", params={"city": "Bangalore"})
    assert cuisines.status_code == 200
    assert "Italian" in cuisines.json()["cuisines"]

    localities = client.get("/api/v1/meta/localities", params={"city": "Bangalore"})
    assert localities.status_code == 200
    assert "HSR" in localities.json()["localities"]

    response = client.post(
        "/api/v1/recommend",
        json={
            "city": "Bangalore",
            "locality": "HSR",
            "budget": 700,
            "cuisines": ["Italian"],
            "min_rating": 4.0,
            "top_n": 3,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "filter_only"
    assert body["request_id"]
    assert body["items"]
    assert body["items"][0]["name"] == "API Italian"
