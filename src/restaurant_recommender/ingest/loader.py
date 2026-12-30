"""Load the Zomato restaurant dataset from Hugging Face."""

from __future__ import annotations

import logging

import pandas as pd
from datasets import load_dataset

from restaurant_recommender.config import HF_DATASET_ID, HF_SPLIT

logger = logging.getLogger(__name__)


def load_raw_dataframe(
    dataset_id: str = HF_DATASET_ID,
    split: str = HF_SPLIT,
) -> pd.DataFrame:
    """Download (or reuse cache) and return the dataset as a DataFrame."""
    logger.info("Loading Hugging Face dataset %s (split=%s)", dataset_id, split)
    dataset = load_dataset(dataset_id, split=split)
    frame = dataset.to_pandas()
    logger.info("Loaded %s rows, %s columns", len(frame), len(frame.columns))
    return frame