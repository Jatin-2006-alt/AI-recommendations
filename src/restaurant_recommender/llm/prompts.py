"""Prompt templates for Gemini ranking / explanation / summary."""

from __future__ import annotations

import json
from typing import Any, Sequence

from restaurant_recommender.catalog.models import RestaurantCandidate, UserPreferences


class PromptBuilder:
    """Single store for Gemini prompts and fallback explanation copy."""

    SYSTEM_INSTRUCTION = """You are a Zomato-style restaurant recommendation assistant.
You rank restaurants and write short, human-like explanations.

Hard rules:
1. Use ONLY restaurants from the provided candidates list.
2. Never invent restaurant names or restaurant_id values.
3. Prefer fit to city, localities/neighborhoods, max budget (cost for two in INR), cuisines, min_rating, and additional_notes.
4. Treat user_preferences.budget as the maximum acceptable cost_for_two in Indian Rupees.
5. Prefer candidates with cost_for_two at or under that budget; if comparing near-budget options, say so.
6. When localities are set, prefer restaurants in those neighborhoods.
7. Return JSON only — no markdown fences, no commentary outside JSON.
8. Explanations must be 1–2 sentences, specific and friendly (mention rating, cost, cuisine, locality, or rest_type when useful).
9. Include a brief comparative summary of the top picks.

Required JSON schema:
{
  "summary": "string",
  "rankings": [
    {
      "restaurant_id": <int from candidates>,
      "rank": <int starting at 1>,
      "explanation": "string"
    }
  ]
}
"""

    USER_TASK = "Rank and explain the best restaurants for this user."
    BUDGET_UNIT = "INR_cost_for_two_max"

    JSON_REPAIR_HINT = (
        "Your previous reply was not valid JSON matching the required schema. "
        "Reply again with JSON only — no markdown — using only restaurant_id values "
        "from the candidates list."
    )
    REPAIR_ORIGINAL_TASK_PREFIX = "Original task:"

    DEFAULT_BACKFILL_EXPLANATION = "A tasty local pick that fits your filters."
    FILTER_ONLY_SUMMARY_PREFIX = (
        "These places stand out for the food and vibe you asked for: "
    )
    FILTER_ONLY_EMPTY_SUMMARY = "No restaurants matched your preferences."
    FILTER_ONLY_DEFAULT_FOOD = "a mix of popular dishes"
    FILTER_ONLY_HIGHLIGHT_FOOD = "great food"
    FILTER_ONLY_WELL_REVIEWED = "It's a well-reviewed local favourite."

    def build_system(self) -> str:
        return self.SYSTEM_INSTRUCTION.strip()

    def build_user_payload(
        self,
        prefs: UserPreferences,
        candidates: Sequence[RestaurantCandidate],
    ) -> dict[str, Any]:
        return {
            "task": self.USER_TASK,
            "top_n": prefs.top_n,
            "user_preferences": {
                "city": prefs.city,
                "localities": list(prefs.localities),
                "locality": prefs.locality,
                "budget": int(prefs.budget),
                "budget_unit": self.BUDGET_UNIT,
                "cuisines": list(prefs.cuisines),
                "cuisine_match": (
                    prefs.cuisine_match.value
                    if hasattr(prefs.cuisine_match, "value")
                    else prefs.cuisine_match
                ),
                "min_rating": prefs.min_rating,
                "additional_notes": prefs.additional_notes or "",
            },
            "candidates": [self._candidate_dict(c) for c in candidates],
        }

    def build_user_message(
        self,
        prefs: UserPreferences,
        candidates: Sequence[RestaurantCandidate],
    ) -> str:
        payload = self.build_user_payload(prefs, candidates)
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def build_repair_message(self, original_user_message: str) -> str:
        return (
            f"{self.JSON_REPAIR_HINT}\n\n"
            f"{self.REPAIR_ORIGINAL_TASK_PREFIX}\n"
            f"{original_user_message}"
        )

    def default_backfill_explanation(self) -> str:
        return self.DEFAULT_BACKFILL_EXPLANATION

    def build_catalog_explanation(self, candidate: RestaurantCandidate) -> str:
        """Human-friendly blurb about the restaurant and its food (no LLM)."""
        cuisines = [c for c in candidate.cuisines if c][:3]
        cuisine_text = (
            ", ".join(cuisines) if cuisines else self.FILTER_ONLY_DEFAULT_FOOD
        )
        place = candidate.neighborhood or candidate.city
        rest_type = ""
        if candidate.rest_type:
            rest_type = candidate.rest_type.split(",")[0].strip().lower()

        if rest_type:
            lead = f"{candidate.name} is a {rest_type} known for {cuisine_text}"
        else:
            lead = f"{candidate.name} is known for {cuisine_text}"
        if place:
            lead += f" in {place}"
        lead += "."

        bits = [lead]
        dish = (candidate.dish_liked or "").strip()
        if dish:
            first_dishes = ", ".join(
                part.strip() for part in dish.split(",")[:2] if part.strip()
            )
            if first_dishes:
                bits.append(f"Guests often recommend the {first_dishes}.")

        rating = candidate.rating
        cost = candidate.cost_for_two
        if rating is not None and cost is not None:
            bits.append(f"It sits at {rating:.1f}★ with about ₹{cost} for two.")
        elif rating is not None:
            bits.append(f"It carries a {rating:.1f}★ rating from diners.")
        elif cost is not None:
            bits.append(f"Plan for about ₹{cost} for two.")

        if candidate.votes and candidate.votes >= 100:
            bits.append(self.FILTER_ONLY_WELL_REVIEWED)

        return " ".join(bits)

    def build_filter_only_summary(
        self,
        items: Sequence[Any],
        candidates: Sequence[RestaurantCandidate],
    ) -> str:
        if not items:
            return self.FILTER_ONLY_EMPTY_SUMMARY
        highlights = []
        for item, candidate in zip(items[:3], candidates[:3], strict=False):
            food = (
                ", ".join(candidate.cuisines[:2])
                if candidate.cuisines
                else self.FILTER_ONLY_HIGHLIGHT_FOOD
            )
            highlights.append(f"{item.name} ({food})")
        return self.FILTER_ONLY_SUMMARY_PREFIX + "; ".join(highlights) + "."

    @staticmethod
    def _candidate_dict(candidate: RestaurantCandidate) -> dict[str, Any]:
        # Keep payload compact for lower Gemini latency.
        return {
            "id": candidate.id,
            "name": candidate.name,
            "neighborhood": candidate.neighborhood,
            "cuisines": list(candidate.cuisines)[:4],
            "rating": candidate.rating,
            "cost_for_two": candidate.cost_for_two,
            "rest_type": candidate.rest_type,
        }


# Backward-compatible aliases for older imports.
SYSTEM_INSTRUCTION = PromptBuilder.SYSTEM_INSTRUCTION
JSON_REPAIR_HINT = PromptBuilder.JSON_REPAIR_HINT
