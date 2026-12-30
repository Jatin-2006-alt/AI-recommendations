from pathlib import Path

import pytest

from restaurant_recommender.catalog.models import CuisineMatch, UserPreferences
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.sqlite_writer import write_catalog
from restaurant_recommender.retrieval.filters import (
    normalize_preferences,
    relax_min_rating,
    widen_budget,
)
from restaurant_recommender.retrieval.scoring import score_candidates
import pandas as pd


def _seed_db(tmp_path: Path) -> Path:
    frame = pd.DataFrame(
        [
            {
                "name": "Cheap Italian",
                "city": "Bangalore",
                "neighborhood": "BTM",
                "listed_in_city": "BTM",
                "address": "BTM, Bangalore",
                "rating": 4.0,
                "votes": 50,
                "cost_for_two": 300,
                "cuisines": ["Italian"],
                "rest_type": "Quick Bites",
                "online_order": 1,
                "book_table": 0,
                "url": "http://cheap",
                "dish_liked": "Pasta",
                "source_row_hash": "r1",
                "usable": True,
            },
            {
                "name": "Mid Italian Cafe",
                "city": "Bangalore",
                "neighborhood": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "Indiranagar, Bangalore",
                "rating": 4.5,
                "votes": 500,
                "cost_for_two": 700,
                "cuisines": ["Italian", "Cafe"],
                "rest_type": "Cafe, Casual Dining",
                "online_order": 1,
                "book_table": 1,
                "url": "http://mid",
                "dish_liked": "Pizza",
                "source_row_hash": "r2",
                "usable": True,
            },
            {
                "name": "Fancy Chinese",
                "city": "Bangalore",
                "neighborhood": "MG Road",
                "listed_in_city": "MG Road",
                "address": "MG Road, Bangalore",
                "rating": 4.8,
                "votes": 900,
                "cost_for_two": 2000,
                "cuisines": ["Chinese"],
                "rest_type": "Fine Dining",
                "online_order": 0,
                "book_table": 1,
                "url": "http://fancy",
                "dish_liked": "Dimsum",
                "source_row_hash": "r3",
                "usable": True,
            },
            {
                "name": "Family Italian",
                "city": "Bangalore",
                "neighborhood": "Jayanagar",
                "listed_in_city": "Jayanagar",
                "address": "Jayanagar, Bangalore",
                "rating": 3.6,
                "votes": 120,
                "cost_for_two": 650,
                "cuisines": ["Italian"],
                "rest_type": "Casual Dining, Family",
                "online_order": 1,
                "book_table": 1,
                "url": "http://family",
                "dish_liked": "Lasagna",
                "source_row_hash": "r4",
                "usable": True,
            },
        ]
    )
    framed = assign_cost_bands(frame, min_city_rows=1)
    db = tmp_path / "catalog.db"
    write_catalog(framed, db, snapshot_version="test", force=True)
    return db


def test_normalize_city_alias_and_budget_widen():
    prefs = UserPreferences(city="Bengaluru", budget=300, cuisines=["Italian"])
    normalized = normalize_preferences(prefs, shortlist_k_default=40)
    assert normalized.city == "Bangalore"
    assert normalized.budget == 300
    assert widen_budget(300) >= 450
    assert relax_min_rating(4.0) == 3.5


def test_hard_filters_budget_and_cuisine(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    result = repo.search_detailed(
        UserPreferences(
            city="Bangalore",
            budget=700,
            cuisines=["Italian"],
            min_rating=4.0,
        )
    )
    assert not result.empty
    names = {c.name for c in result.candidates}
    assert "Mid Italian Cafe" in names
    assert "Fancy Chinese" not in names


def test_locality_filter(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    localities = repo.list_localities(city="Bangalore")
    assert "Indiranagar" in localities
    result = repo.search_detailed(
        UserPreferences(
            city="Bangalore",
            locality="Indiranagar",
            budget=800,
            cuisines=["Italian"],
            min_rating=0,
        )
    )
    assert not result.empty
    assert all(
        c.neighborhood == "Indiranagar" or c.listed_in_city == "Indiranagar"
        for c in result.candidates
    )
    assert {c.name for c in result.candidates} == {"Mid Italian Cafe"}


def test_multi_locality_filter(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    result = repo.search_detailed(
        UserPreferences(
            city="Bangalore",
            localities=["Indiranagar", "BTM"],
            budget=800,
            cuisines=[],
            min_rating=0,
        )
    )
    assert not result.empty
    names = {c.name for c in result.candidates}
    assert "Mid Italian Cafe" in names
    assert "Cheap Italian" in names
    assert "Fancy Chinese" not in names


def test_cuisine_match_all(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    result = repo.search_detailed(
        UserPreferences(
            city="Bangalore",
            budget=800,
            cuisines=["Italian", "Cafe"],
            cuisine_match=CuisineMatch.ALL,
            min_rating=0,
        )
    )
    assert [c.name for c in result.candidates] == ["Mid Italian Cafe"]


def test_keyword_scoring_boosts_matching_notes():
    from restaurant_recommender.catalog.models import RestaurantCandidate

    items = [
        RestaurantCandidate(
            id=1,
            name="Mid Italian Cafe",
            city="Bangalore",
            cuisines=["Italian"],
            rating=4.5,
            votes=500,
            rest_type="Cafe",
        ),
        RestaurantCandidate(
            id=2,
            name="Family Italian",
            city="Bangalore",
            cuisines=["Italian"],
            rating=3.6,
            votes=120,
            rest_type="Casual Dining, Family",
        ),
    ]
    ranked = score_candidates(
        items,
        requested_cuisines=["Italian"],
        keywords=("family", "friendly"),
    )
    family = next(c for c in ranked if c.name == "Family Italian")
    mid = next(c for c in ranked if c.name == "Mid Italian Cafe")
    assert family.retrieval_score > 0
    assert family.retrieval_score >= mid.retrieval_score * 0.5


def test_unknown_city_returns_explicit_empty(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    result = repo.search_detailed(UserPreferences(city="Delhi", budget=500))
    assert result.empty
    assert result.empty_message
    assert "Delhi" in (result.empty_message or "")
    assert "Bangalore" in result.suggested_cities


def test_budget_fallback_widens(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    # Tight budget + Italian + high rating should widen and/or drop cuisine.
    result = repo.search_detailed(
        UserPreferences(
            city="Bangalore",
            budget=250,
            cuisines=["Italian"],
            min_rating=4.7,
        )
    )
    assert result.warnings or result.candidates


def test_repository_search_returns_list(tmp_path: Path):
    repo = RestaurantRepository(_seed_db(tmp_path))
    candidates = repo.search(
        UserPreferences(city="blr", budget=700, cuisines=["Italian"])
    )
    assert isinstance(candidates, list)
    assert all(c.id for c in candidates)


@pytest.mark.parametrize(
    "budget,expected_min",
    [
        (300, 450),
        (500, 650),
        (1200, 1500),
    ],
)
def test_widen_budget(budget: int, expected_min: int):
    assert widen_budget(budget) >= expected_min


def test_legacy_budget_string_coercion():
    prefs = UserPreferences(city="Bangalore", budget="medium")  # type: ignore[arg-type]
    assert prefs.budget == 500


def test_score_candidates_orders_by_score():
    from restaurant_recommender.catalog.models import RestaurantCandidate

    items = [
        RestaurantCandidate(
            id=1, name="A", city="Bangalore", cuisines=["Italian"], rating=3.0, votes=10
        ),
        RestaurantCandidate(
            id=2, name="B", city="Bangalore", cuisines=["Italian"], rating=4.8, votes=1000
        ),
    ]
    ranked = score_candidates(items, requested_cuisines=["Italian"], keywords=[])
    assert ranked[0].name == "B"
    assert ranked[0].retrieval_score >= ranked[1].retrieval_score
