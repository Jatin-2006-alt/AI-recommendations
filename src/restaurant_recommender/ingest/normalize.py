"""Clean and map raw Hugging Face rows into a canonical catalog frame."""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import pandas as pd

from restaurant_recommender.config import CITY_ALIASES, METRO_CITY_PATTERNS

logger = logging.getLogger(__name__)

RATE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*/\s*5")
NON_DIGIT = re.compile(r"[^\d]")


def normalize_city(value: Any) -> str | None:
    """Normalize a metro-city label (aliases + light casing)."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text:
        return None
    alias = CITY_ALIASES.get(text.lower())
    if alias:
        return alias
    return " ".join(part.capitalize() for part in text.split())


def extract_metro_city(address: Any, listed_in_city: Any = None) -> str | None:
    """
    Infer metro city from address text.

    The HF Zomato dump stores Bangalore *areas* in `listed_in(city)` (BTM, HSR, …).
    User-facing location filters expect metro cities (e.g. Bangalore).
    """
    if address is not None and not (isinstance(address, float) and pd.isna(address)):
        text = str(address).strip().lower()
        # Prefer matches near the end of the address (…, Bangalore).
        for metro in sorted(METRO_CITY_PATTERNS, key=len, reverse=True):
            if metro in text:
                return normalize_city(metro)

    # Rare fallback: only if listed_in already looks like a metro city.
    if listed_in_city is not None and not (
        isinstance(listed_in_city, float) and pd.isna(listed_in_city)
    ):
        candidate = normalize_city(listed_in_city)
        if candidate and candidate.lower() in {m.lower() for m in CITY_ALIASES.values()} | {
            "Mumbai",
            "Hyderabad",
            "Chennai",
            "Kolkata",
            "Pune",
            "Gurgaon",
            "Gurugram",
            "Noida",
            "Delhi",
            "Bangalore",
        }:
            return candidate
    return None


def normalize_area(value: Any) -> str | None:
    """Keep listing/neighborhood labels without aggressive title-casing of acronyms."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text or None


def parse_rating(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    if not text or text.upper() in {"NEW", "-", "NAN", "NONE"}:
        return None
    match = RATE_PATTERN.search(text)
    if not match:
        return None
    rating = float(match.group(1))
    if rating < 0 or rating > 5:
        return None
    return rating


def parse_cost(value: Any) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    digits = NON_DIGIT.sub("", str(value))
    if not digits:
        return None
    cost = int(digits)
    return cost if cost > 0 else None


def parse_votes(value: Any) -> int:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    text = str(value).replace(",", "").strip()
    if not text:
        return 0
    try:
        return max(0, int(float(text)))
    except ValueError:
        return 0


def parse_yes_no(value: Any) -> int | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip().lower()
    if text in {"yes", "y", "true", "1"}:
        return 1
    if text in {"no", "n", "false", "0"}:
        return 0
    return None


def split_cuisines(value: Any) -> list[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    parts = [part.strip() for part in str(value).split(",")]
    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        if not part:
            continue
        name = " ".join(token.capitalize() for token in part.split())
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(name)
    return cleaned


def row_hash(
    name: str,
    city: str,
    neighborhood: str | None,
    address: str | None,
    url: str | None,
) -> str:
    payload = "|".join(
        [
            name.lower().strip(),
            city.lower().strip(),
            (neighborhood or "").lower().strip(),
            (address or "").lower().strip(),
            (url or "").lower().strip(),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _pick_column(frame: pd.DataFrame, *candidates: str) -> str | None:
    lower_map = {col.lower(): col for col in frame.columns}
    for candidate in candidates:
        if candidate.lower() in lower_map:
            return lower_map[candidate.lower()]
    return None


def _optional_str_series(series: pd.Series | None, length: int) -> pd.Series:
    if series is None:
        return pd.Series([None] * length, dtype=object)
    return series.where(series.notna(), None).map(
        lambda value: str(value).strip() or None if value is not None else None
    )


def normalize_raw_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Map raw HF columns to canonical fields and mark usable rows."""
    name_col = _pick_column(raw, "name")
    city_col = _pick_column(raw, "listed_in(city)", "listed_in_city", "city")
    neighborhood_col = _pick_column(raw, "location")
    address_col = _pick_column(raw, "address")
    rate_col = _pick_column(raw, "rate", "rating")
    votes_col = _pick_column(raw, "votes")
    cost_col = _pick_column(
        raw,
        "approx_cost(for two people)",
        "approx_cost_for_two_people",
        "average_cost_for_two",
        "cost",
    )
    cuisine_col = _pick_column(raw, "cuisines")
    rest_type_col = _pick_column(raw, "rest_type")
    online_col = _pick_column(raw, "online_order")
    book_col = _pick_column(raw, "book_table")
    url_col = _pick_column(raw, "url")
    dish_col = _pick_column(raw, "dish_liked")

    if name_col is None:
        raise ValueError("Dataset is missing a restaurant name column")
    if city_col is None:
        raise ValueError("Dataset is missing a city column (expected listed_in(city))")

    n = len(raw)
    names = raw[name_col].map(lambda value: str(value).strip() if pd.notna(value) else "")
    keep = names.ne("")
    work = raw.loc[keep].copy()
    names = names.loc[keep]

    addresses = _optional_str_series(work[address_col] if address_col else None, len(work))
    addresses.index = work.index
    listed_areas = work[city_col].map(normalize_area)
    neighborhoods = (
        work[neighborhood_col].map(normalize_area)
        if neighborhood_col
        else listed_areas.copy()
    )
    # Prefer `location`; fall back to listed-in area when location is missing.
    neighborhoods = neighborhoods.fillna(listed_areas)

    cities = pd.Series(
        [
            extract_metro_city(address, listed)
            for address, listed in zip(addresses, listed_areas, strict=True)
        ],
        index=work.index,
    )

    ratings = (
        work[rate_col].map(parse_rating)
        if rate_col
        else pd.Series([None] * len(work), index=work.index)
    )
    votes = (
        work[votes_col].map(parse_votes)
        if votes_col
        else pd.Series([0] * len(work), index=work.index)
    )
    costs = (
        work[cost_col].map(parse_cost)
        if cost_col
        else pd.Series([None] * len(work), index=work.index)
    )
    cuisines = (
        work[cuisine_col].map(split_cuisines)
        if cuisine_col
        else pd.Series([[] for _ in range(len(work))], index=work.index)
    )
    rest_types = _optional_str_series(work[rest_type_col] if rest_type_col else None, len(work))
    online = (
        work[online_col].map(parse_yes_no)
        if online_col
        else pd.Series([None] * len(work), index=work.index)
    )
    book = (
        work[book_col].map(parse_yes_no)
        if book_col
        else pd.Series([None] * len(work), index=work.index)
    )
    urls = _optional_str_series(work[url_col] if url_col else None, len(work))
    dishes = _optional_str_series(work[dish_col] if dish_col else None, len(work))

    rest_types.index = work.index
    urls.index = work.index
    dishes.index = work.index

    hashes = [
        row_hash(
            str(name),
            str(city or ""),
            neighborhood,
            address,
            url,
        )
        for name, city, neighborhood, address, url in zip(
            names,
            cities,
            neighborhoods,
            addresses,
            urls,
            strict=True,
        )
    ]

    # Filterable for Phase 2: metro city + cuisine + at least one ranking/cost signal.
    usable = (
        cities.notna()
        & cuisines.map(bool)
        & (ratings.notna() | (votes > 0) | costs.notna())
    )

    frame = pd.DataFrame(
        {
            "name": names.to_numpy(),
            "city": cities.to_numpy(),
            "neighborhood": neighborhoods.to_numpy(),
            "listed_in_city": listed_areas.to_numpy(),
            "address": addresses.to_numpy(),
            "rating": ratings.to_numpy(),
            "votes": votes.to_numpy(),
            "cost_for_two": costs.to_numpy(),
            "cuisines": cuisines.to_numpy(),
            "rest_type": rest_types.to_numpy(),
            "online_order": online.to_numpy(),
            "book_table": book.to_numpy(),
            "url": urls.to_numpy(),
            "dish_liked": dishes.to_numpy(),
            "source_row_hash": hashes,
            "usable": usable.to_numpy(),
        }
    )

    if frame.empty:
        raise ValueError("Normalization produced zero rows")

    before = len(frame)
    frame = (
        frame.sort_values(["votes", "rating"], ascending=[False, False], na_position="last")
        .drop_duplicates(subset=["name", "city", "neighborhood"], keep="first")
        .reset_index(drop=True)
    )
    logger.info(
        "Normalized %s raw rows → %s kept with name → %s after dedupe (usable=%s)",
        n,
        before,
        len(frame),
        int(frame["usable"].sum()),
    )
    return frame
