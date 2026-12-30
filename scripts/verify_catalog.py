#!/usr/bin/env python
"""Quick catalog sanity checks after ingest."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "catalog.db"


def main() -> int:
    if not DB.exists():
        print(f"Missing DB: {DB}")
        return 1
    conn = sqlite3.connect(DB)
    meta = dict(conn.execute("SELECT key, value FROM dataset_meta").fetchall())
    italian = conn.execute(
        """
        SELECT COUNT(DISTINCT r.id)
        FROM restaurants r
        JOIN restaurant_cuisines rc ON r.id = rc.restaurant_id
        JOIN cuisines c ON c.id = rc.cuisine_id
        WHERE r.city = 'Bangalore' AND c.name LIKE '%Italian%'
        """
    ).fetchone()[0]
    print("meta:", meta)
    print("bangalore_italian_restaurants:", italian)
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())