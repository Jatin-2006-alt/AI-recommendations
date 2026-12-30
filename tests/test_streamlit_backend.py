from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient
from starlette.testclient import TestClient as StarletteClient

from restaurant_recommender.api.deps import get_engine, get_repository
from restaurant_recommender.api.main import create_streamlit_api
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.sqlite_writer import write_catalog
from restaurant_recommender.runtime import cors_allow_credentials, cors_allow_origins
from restaurant_recommender.services.cache import RecommendationCache
from restaurant_recommender.services.recommend import RecommendationEngine

ROOT = Path(__file__).resolve().parents[1]


def _seed_db(tmp_path: Path) -> Path:
    frame = pd.DataFrame(
        [
            {
                "name": "Cloud Italian",
                "city": "Bangalore",
                "neighborhood": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "Indiranagar, Bangalore",
                "rating": 4.5,
                "votes": 180,
                "cost_for_two": 700,
                "cuisines": ["Italian"],
                "rest_type": "Casual Dining",
                "online_order": 1,
                "book_table": 0,
                "url": "http://cloud",
                "dish_liked": None,
                "source_row_hash": "c1",
                "usable": True,
            }
        ]
    )
    framed = assign_cost_bands(frame, min_city_rows=1)
    db = tmp_path / "catalog.db"
    write_catalog(framed, db, snapshot_version="vcloud", force=True)
    return db


def test_cors_wildcard_disables_credentials(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*")
    from restaurant_recommender.config import reload_from_env

    reload_from_env()
    assert cors_allow_origins() == ["*"]
    assert cors_allow_credentials() is False


def test_mounted_streamlit_api_serves_vercel_paths(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    engine = RecommendationEngine(
        repository=repo,
        cache=RecommendationCache(tmp_path / "cache.db"),
        retrieval_only=True,
    )
    api = create_streamlit_api()
    api.dependency_overrides[get_repository] = lambda: repo
    api.dependency_overrides[get_engine] = lambda: engine

    client = TestClient(api)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["database_present"] is True

    localities = client.get("/v1/meta/localities", params={"city": "Bangalore"})
    assert localities.status_code == 200
    assert "Indiranagar" in localities.json()["localities"]

    response = client.post(
        "/v1/recommend",
        json={
            "city": "Bangalore",
            "budget": 800,
            "cuisines": ["Italian"],
            "min_rating": 4.0,
            "top_n": 5,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["items"]
    assert payload["items"][0]["name"] == "Cloud Italian"


def test_streamlit_asgi_app_exposes_api_mount(tmp_path: Path, monkeypatch):
    db = _seed_db(tmp_path)
    monkeypatch.setenv("DATABASE_PATH", str(db))
    monkeypatch.setenv("CACHE_DB_PATH", str(tmp_path / "cache.db"))
    monkeypatch.setenv("RETRIEVAL_ONLY", "1")
    from restaurant_recommender.config import reload_from_env

    reload_from_env()
    get_repository.cache_clear()
    get_engine.cache_clear()

    module_name = "zest_streamlit_backend"
    spec = importlib.util.spec_from_file_location(
        module_name,
        ROOT / "app" / "streamlit_backend.py",
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    client = StarletteClient(module.app)
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database_present"] is True

    localities = client.get("/api/v1/meta/localities", params={"city": "Bangalore"})
    assert localities.status_code == 200
    assert "Indiranagar" in localities.json()["localities"]

    recommend = client.post(
        "/api/v1/recommend",
        json={
            "city": "Bangalore",
            "budget": 800,
            "cuisines": ["Italian"],
            "min_rating": 4.0,
            "top_n": 5,
        },
    )
    assert recommend.status_code == 200
    assert recommend.json()["items"][0]["name"] == "Cloud Italian"
