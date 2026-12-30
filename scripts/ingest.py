#!/usr/bin/env python
"""Thin wrapper so `python scripts/ingest.py` works without installing the package."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from restaurant_recommender.ingest.cli import main

if __name__ == "__main__":
    raise SystemExit(main())