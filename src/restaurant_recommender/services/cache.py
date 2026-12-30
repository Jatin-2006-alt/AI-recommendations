"""SQLite-backed TTL cache for Gemini ranking payloads."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Any

from restaurant_recommender import config
from restaurant_recommender.catalog.models import UserPreferences

logger = logging.getLogger(__name__)


class RecommendationCache:
    def __init__(
        self,
        db_path: Path | str | None = None,
        *,
        ttl_seconds: int | None = None,
    ) -> None:
        self.db_path = Path(db_path or config.CACHE_DB_PATH)
        self.ttl_seconds = (
            config.CACHE_TTL_SECONDS if ttl_seconds is None else ttl_seconds
        )
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _ensure_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS llm_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at REAL NOT NULL,
                    expires_at REAL NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_llm_cache_expires ON llm_cache(expires_at)"
            )
            conn.commit()

    @staticmethod
    def make_key(
        prefs: UserPreferences,
        *,
        dataset_version: str,
        shortlist_ids: list[int],
        model: str,
    ) -> str:
        canonical = {
            "city": prefs.city.strip().lower(),
            "localities": [name.strip().lower() for name in prefs.localities],
            "locality": (prefs.locality or "").strip().lower(),
            "budget": int(prefs.budget),
            "cuisines": [c.lower() for c in prefs.cuisines],
            "cuisine_match": prefs.cuisine_match.value,
            "min_rating": prefs.min_rating,
            "additional_notes": (prefs.additional_notes or "").strip().lower(),
            "top_n": prefs.top_n,
            "dataset_version": dataset_version,
            "shortlist_ids": sorted(int(i) for i in shortlist_ids),
            "model": model,
        }
        blob = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def get(self, cache_key: str) -> dict[str, Any] | None:
        now = time.time()
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT payload, expires_at
                FROM llm_cache
                WHERE cache_key = ?
                """,
                (cache_key,),
            ).fetchone()
            if row is None:
                return None
            if float(row["expires_at"]) < now:
                conn.execute("DELETE FROM llm_cache WHERE cache_key = ?", (cache_key,))
                conn.commit()
                return None
            try:
                return json.loads(row["payload"])
            except json.JSONDecodeError:
                logger.warning("Corrupt cache payload for key=%s; deleting", cache_key[:12])
                conn.execute("DELETE FROM llm_cache WHERE cache_key = ?", (cache_key,))
                conn.commit()
                return None

    def set(self, cache_key: str, payload: dict[str, Any]) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO llm_cache (cache_key, payload, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload = excluded.payload,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (
                    cache_key,
                    json.dumps(payload, ensure_ascii=False),
                    now,
                    now + self.ttl_seconds,
                ),
            )
            conn.commit()

    def clear_expired(self) -> int:
        now = time.time()
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM llm_cache WHERE expires_at < ?",
                (now,),
            )
            conn.commit()
            return int(cursor.rowcount or 0)
