"""Persist normalized restaurants into SQLite with cuisine join tables."""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS restaurants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    neighborhood TEXT,
    listed_in_city TEXT,
    address TEXT,
    rating REAL,
    votes INTEGER DEFAULT 0,
    cost_for_two INTEGER,
    cost_band TEXT CHECK (cost_band IN ('low', 'medium', 'high') OR cost_band IS NULL),
    rest_type TEXT,
    online_order INTEGER,
    book_table INTEGER,
    url TEXT,
    dish_liked TEXT,
    source_row_hash TEXT NOT NULL UNIQUE,
    usable INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_restaurants_city ON restaurants(city);
CREATE INDEX IF NOT EXISTS idx_restaurants_neighborhood ON restaurants(neighborhood);
CREATE INDEX IF NOT EXISTS idx_restaurants_rating ON restaurants(rating);
CREATE INDEX IF NOT EXISTS idx_restaurants_cost_band ON restaurants(cost_band);
CREATE INDEX IF NOT EXISTS idx_restaurants_city_rating ON restaurants(city, rating DESC);
CREATE INDEX IF NOT EXISTS idx_restaurants_usable ON restaurants(usable);

CREATE TABLE IF NOT EXISTS cuisines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS restaurant_cuisines (
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    cuisine_id INTEGER NOT NULL REFERENCES cuisines(id) ON DELETE CASCADE,
    PRIMARY KEY (restaurant_id, cuisine_id)
);

CREATE INDEX IF NOT EXISTS idx_rc_cuisine ON restaurant_cuisines(cuisine_id);

CREATE TABLE IF NOT EXISTS dataset_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def reset_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP TABLE IF EXISTS restaurant_cuisines;
        DROP TABLE IF EXISTS cuisines;
        DROP TABLE IF EXISTS restaurants;
        DROP TABLE IF EXISTS dataset_meta;
        """
    )
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def write_catalog(
    frame: pd.DataFrame,
    db_path: Path,
    *,
    snapshot_version: str,
    force: bool = False,
    meta: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Write restaurants + cuisines. With force=True, rebuild tables."""
    conn = _connect(db_path)
    try:
        if force:
            reset_schema(conn)
        else:
            ensure_schema(conn)

        cuisine_cache: dict[str, int] = {}
        inserted = 0
        skipped = 0
        links = 0

        usable_frame = frame[frame["usable"]].copy() if "usable" in frame.columns else frame

        for _, row in usable_frame.iterrows():
            city = row.get("city")
            if city is None or (isinstance(city, float) and pd.isna(city)):
                skipped += 1
                continue

            payload = (
                row["name"],
                str(city),
                row.get("neighborhood"),
                row.get("listed_in_city"),
                row.get("address"),
                None if pd.isna(row.get("rating")) else row.get("rating"),
                int(row.get("votes") or 0),
                None if pd.isna(row.get("cost_for_two")) else int(row["cost_for_two"]),
                None if pd.isna(row.get("cost_band")) else row.get("cost_band"),
                row.get("rest_type"),
                None if pd.isna(row.get("online_order")) else int(row["online_order"]),
                None if pd.isna(row.get("book_table")) else int(row["book_table"]),
                row.get("url"),
                row.get("dish_liked"),
                row["source_row_hash"],
                1 if bool(row.get("usable", True)) else 0,
            )

            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO restaurants (
                    name, city, neighborhood, listed_in_city, address, rating, votes,
                    cost_for_two, cost_band, rest_type, online_order, book_table, url,
                    dish_liked, source_row_hash, usable
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                payload,
            )
            if cursor.rowcount == 0:
                skipped += 1
                continue

            restaurant_id = cursor.lastrowid
            inserted += 1

            cuisines = row.get("cuisines") or []
            if isinstance(cuisines, str):
                cuisines = [c.strip() for c in cuisines.split(",") if c.strip()]

            for cuisine_name in cuisines:
                cuisine_id = cuisine_cache.get(cuisine_name)
                if cuisine_id is None:
                    conn.execute(
                        "INSERT OR IGNORE INTO cuisines (name) VALUES (?)",
                        (cuisine_name,),
                    )
                    cuisine_id = conn.execute(
                        "SELECT id FROM cuisines WHERE name = ?",
                        (cuisine_name,),
                    ).fetchone()[0]
                    cuisine_cache[cuisine_name] = cuisine_id
                conn.execute(
                    """
                    INSERT OR IGNORE INTO restaurant_cuisines (restaurant_id, cuisine_id)
                    VALUES (?, ?)
                    """,
                    (restaurant_id, cuisine_id),
                )
                links += 1

        meta_payload = {
            "snapshot_version": snapshot_version,
            "restaurant_count": str(inserted if force else _count(conn, "restaurants")),
            "cuisine_count": str(_count(conn, "cuisines")),
            **(meta or {}),
        }
        for key, value in meta_payload.items():
            conn.execute(
                """
                INSERT INTO dataset_meta (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )

        conn.commit()
        stats = {
            "db_path": str(db_path),
            "inserted": inserted,
            "skipped_duplicates_or_invalid": skipped,
            "cuisine_links": links,
            "restaurants_total": _count(conn, "restaurants"),
            "cuisines_total": _count(conn, "cuisines"),
        }
        logger.info("SQLite write complete: %s", stats)
        return stats
    finally:
        conn.close()


def _count(conn: sqlite3.Connection, table: str) -> int:
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def sample_query_italian(db_path: Path, city_like: str = "%Bangalore%", limit: int = 10) -> list[dict[str, Any]]:
    """Sample verification query: city + Italian cuisine."""
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT r.id, r.name, r.city, r.neighborhood, r.rating, r.cost_for_two, r.cost_band,
                   GROUP_CONCAT(c.name, ', ') AS cuisines
            FROM restaurants r
            JOIN restaurant_cuisines rc ON rc.restaurant_id = r.id
            JOIN cuisines c ON c.id = rc.cuisine_id
            WHERE r.city LIKE ?
              AND r.id IN (
                  SELECT rc2.restaurant_id
                  FROM restaurant_cuisines rc2
                  JOIN cuisines c2 ON c2.id = rc2.cuisine_id
                  WHERE c2.name LIKE '%Italian%'
              )
            GROUP BY r.id
            ORDER BY (r.rating IS NULL), r.rating DESC, r.votes DESC
            LIMIT ?
            """,
            (city_like, limit),
        ).fetchall()
        columns = [
            "id",
            "name",
            "city",
            "neighborhood",
            "rating",
            "cost_for_two",
            "cost_band",
            "cuisines",
        ]
        return [dict(zip(columns, row)) for row in rows]
    finally:
        conn.close()