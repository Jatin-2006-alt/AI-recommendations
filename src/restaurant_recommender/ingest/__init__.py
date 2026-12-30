"""Data ingestion: Hugging Face → normalize → Parquet + SQLite."""

from restaurant_recommender.ingest.pipeline import run_ingest

__all__ = ["run_ingest"]