"""Expand free-text preference notes into searchable catalog tags."""

from __future__ import annotations

import re

_TOKEN_SPLIT = re.compile(r"[,;/|\s]+")

# Phrase patterns → catalog-friendly keywords (dish_liked, rest_type, cuisines, name).
_NOTE_EXPANSIONS: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (
        re.compile(r"family[\s-]?friendly|with\s+kids|children|kid[\s-]?friendly"),
        ("family", "casual dining", "kids"),
    ),
    (
        re.compile(r"outdoor|rooftop|garden|al\s*fresco|deck|terrace"),
        ("outdoor", "rooftop", "garden", "terrace"),
    ),
    (
        re.compile(r"pure\s*veg|vegetarian|veg\s+only|jain"),
        ("veg", "vegetarian", "pure veg", "jain"),
    ),
    (
        re.compile(r"date\s*night|romantic|anniversary|intimate"),
        ("fine dining", "cafe", "bar", "lounge"),
    ),
    (
        re.compile(r"quick\s*service|quick\s*bite|fast\s*food|in\s*a\s*hurry|grab\s*and\s*go"),
        ("quick bites", "delivery", "takeaway", "fast food"),
    ),
    (
        re.compile(r"team\s*lunch|office\s*lunch|work\s*lunch|group\s*lunch"),
        ("casual dining", "buffet", "north indian", "biryani"),
    ),
    (
        re.compile(r"celebration|birthday|party|large\s*group|big\s*group"),
        ("bar", "pub", "buffet", "brewery", "lounge"),
    ),
    (
        re.compile(r"live\s*music|nightlife|drinks|cocktails|beer"),
        ("bar", "pub", "brewery", "lounge", "microbrewery"),
    ),
    (
        re.compile(r"dessert|sweet|cake|ice\s*cream"),
        ("dessert", "bakery", "ice cream", "cafe"),
    ),
    (
        re.compile(r"breakfast|brunch|morning"),
        ("cafe", "bakery", "breakfast", "continental"),
    ),
    (
        re.compile(r"spicy|street\s*food|chaat"),
        ("street food", "chaat", "spicy", "north indian"),
    ),
    (
        re.compile(r"seafood|fish|prawn"),
        ("seafood", "fish", "coastal"),
    ),
)

# Tokens that are noise when notes include dining-mode boilerplate from the UI.
_STOPWORDS = frozenset(
    {
        "and",
        "the",
        "for",
        "with",
        "preferred",
        "dine",
        "dine-in",
        "delivery",
        "both",
        "want",
        "need",
        "please",
        "very",
        "some",
        "any",
    }
)


def extract_preference_keywords(notes: str) -> tuple[str, ...]:
    """Turn additional_notes into ranking keywords (phrases + tokens)."""
    if not notes:
        return ()

    text = notes.lower().strip()
    ordered: list[str] = []
    seen: set[str] = set()

    def _add(term: str) -> None:
        cleaned = term.strip().lower()
        if len(cleaned) < 3 or cleaned in _STOPWORDS or cleaned in seen:
            return
        seen.add(cleaned)
        ordered.append(cleaned)

    for pattern, expansions in _NOTE_EXPANSIONS:
        if pattern.search(text):
            for term in expansions:
                _add(term)

    for token in _TOKEN_SPLIT.split(text):
        cleaned = token.strip(".-_")
        if cleaned in _STOPWORDS:
            continue
        _add(cleaned)

    return tuple(ordered)
