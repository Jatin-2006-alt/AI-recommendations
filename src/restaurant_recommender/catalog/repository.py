"""SQLite-backed restaurant catalog access for deterministic retrieval."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable, Sequence

from restaurant_recommender.catalog.models import (
    CuisineMatch,
    RestaurantCandidate,
    SearchResult,
    UserPreferences,
)
from restaurant_recommender import config


class RestaurantRepository:
    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path or config.DEFAULT_DB_PATH)

    def search(self, prefs: UserPreferences) -> list[RestaurantCandidate]:
        """Architecture API: preferences → ranked shortlist (no LLM)."""
        return self.search_detailed(prefs).candidates

    def search_detailed(self, prefs: UserPreferences) -> SearchResult:
        from restaurant_recommender.retrieval.service import RetrievalService

        return RetrievalService(repository=self).search(prefs)

    def connect(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Catalog DB not found at {self.db_path}. Run scripts/ingest.py first."
            )
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def list_cities(self) -> list[str]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT city
                FROM restaurants
                WHERE usable = 1 AND city IS NOT NULL
                ORDER BY city
                """
            ).fetchall()
        return [str(row["city"]) for row in rows]

    def list_cuisines(self, city: str | None = None) -> list[str]:
        sql = """
            SELECT DISTINCT c.name
            FROM cuisines c
            JOIN restaurant_cuisines rc ON rc.cuisine_id = c.id
            JOIN restaurants r ON r.id = rc.restaurant_id
            WHERE r.usable = 1
        """
        params: list[object] = []
        if city:
            sql += " AND r.city = ?"
            params.append(city)
        sql += " ORDER BY c.name"
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [str(row["name"]) for row in rows]

    def list_localities(self, city: str | None = None) -> list[str]:
        """Distinct neighborhoods for the city dropdown (sorted A–Z)."""
        sql = """
            SELECT DISTINCT neighborhood
            FROM restaurants
            WHERE usable = 1
              AND neighborhood IS NOT NULL
              AND TRIM(neighborhood) != ''
        """
        params: list[object] = []
        if city:
            sql += " AND city = ?"
            params.append(city)
        sql += " ORDER BY neighborhood"
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [str(row["neighborhood"]) for row in rows]

    def resolve_city(self, city: str) -> str | None:
        """Exact city match, else case-insensitive match against catalog."""
        cities = self.list_cities()
        exact = {c: c for c in cities}
        if city in exact:
            return city
        lower_map = {c.lower(): c for c in cities}
        return lower_map.get(city.lower())

    def suggest_cities(self, *, limit: int = 5) -> list[str]:
        return self.list_cities()[:limit]

    def fetch_filtered(
        self,
        *,
        city: str,
        max_cost_for_two: int | None,
        min_rating: float,
        cuisines: Sequence[str],
        cuisine_match: CuisineMatch,
        limit: int,
        locality: str | None = None,
        localities: Sequence[str] | None = None,
    ) -> list[RestaurantCandidate]:
        """Apply hard filters and return raw candidates (unsorted soft score)."""
        where = ["r.usable = 1", "r.city = ?"]
        params: list[object] = [city]

        area_names = [
            name.strip()
            for name in (*(localities or ()), *((locality,) if locality else ()))
            if name and str(name).strip()
        ]
        # Preserve order, drop duplicates (case-insensitive).
        seen_areas: set[str] = set()
        areas: list[str] = []
        for name in area_names:
            key = name.lower()
            if key in seen_areas:
                continue
            seen_areas.add(key)
            areas.append(name)

        if areas:
            placeholders = ", ".join("?" for _ in areas)
            where.append(
                f"(r.neighborhood IN ({placeholders}) OR r.listed_in_city IN ({placeholders}))"
            )
            params.extend(areas)
            params.extend(areas)

        if min_rating > 0:
            where.append("r.rating IS NOT NULL AND r.rating >= ?")
            params.append(min_rating)

        if max_cost_for_two is not None and max_cost_for_two > 0:
            where.append("r.cost_for_two IS NOT NULL AND r.cost_for_two <= ?")
            params.append(int(max_cost_for_two))

        cuisine_clause, cuisine_params = _cuisine_subquery(cuisines, cuisine_match)
        if cuisine_clause:
            where.append(f"r.id IN ({cuisine_clause})")
            params.extend(cuisine_params)

        sql = f"""
            SELECT
                r.id,
                r.name,
                r.city,
                r.neighborhood,
                r.listed_in_city,
                r.address,
                r.rating,
                r.votes,
                r.cost_for_two,
                r.cost_band,
                r.rest_type,
                r.dish_liked,
                r.url,
                GROUP_CONCAT(c.name, ', ') AS cuisines_display
            FROM restaurants r
            LEFT JOIN restaurant_cuisines rc ON rc.restaurant_id = r.id
            LEFT JOIN cuisines c ON c.id = rc.cuisine_id
            WHERE {' AND '.join(where)}
            GROUP BY r.id
            ORDER BY r.rating DESC, r.votes DESC
            LIMIT ?
        """
        params.append(limit)

        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [_row_to_candidate(row) for row in rows]


def _cuisine_subquery(
    cuisines: Sequence[str],
    cuisine_match: CuisineMatch,
) -> tuple[str | None, list[object]]:
    cleaned = [c.strip() for c in cuisines if c and c.strip()]
    if not cleaned:
        return None, []

    placeholders = ", ".join("?" for _ in cleaned)
    # Case-insensitive match via LOWER on both sides.
    lower_values = [c.lower() for c in cleaned]
    if cuisine_match == CuisineMatch.ALL:
        sql = f"""
            SELECT rc.restaurant_id
            FROM restaurant_cuisines rc
            JOIN cuisines c ON c.id = rc.cuisine_id
            WHERE LOWER(c.name) IN ({placeholders})
            GROUP BY rc.restaurant_id
            HAVING COUNT(DISTINCT LOWER(c.name)) >= ?
        """
        return sql, [*lower_values, len(lower_values)]

    sql = f"""
        SELECT DISTINCT rc.restaurant_id
        FROM restaurant_cuisines rc
        JOIN cuisines c ON c.id = rc.cuisine_id
        WHERE LOWER(c.name) IN ({placeholders})
    """
    return sql, lower_values


def _row_to_candidate(row: sqlite3.Row) -> RestaurantCandidate:
    display = row["cuisines_display"] or ""
    cuisines = [part.strip() for part in display.split(",") if part.strip()]
    return RestaurantCandidate(
        id=int(row["id"]),
        name=str(row["name"]),
        city=str(row["city"]),
        neighborhood=row["neighborhood"],
        listed_in_city=row["listed_in_city"],
        address=row["address"],
        cuisines=cuisines,
        rating=float(row["rating"]) if row["rating"] is not None else None,
        votes=int(row["votes"] or 0),
        cost_for_two=int(row["cost_for_two"]) if row["cost_for_two"] is not None else None,
        cost_band=row["cost_band"],
        rest_type=row["rest_type"],
        dish_liked=row["dish_liked"],
        url=row["url"],
    )


def unique_preserve(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        out.append(item)
    return out