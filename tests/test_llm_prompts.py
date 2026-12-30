import json

from restaurant_recommender.catalog.models import RestaurantCandidate, UserPreferences
from restaurant_recommender.catalog.models import RankedRecommendation
from restaurant_recommender.llm.prompts import PromptBuilder


def test_system_instruction_has_grounding_rules():
    builder = PromptBuilder()
    text = builder.build_system()
    assert "ONLY restaurants" in text or "only" in text.lower()
    assert "JSON" in text
    assert "cost for two" in text.lower() or "cost_for_two" in text.lower()
    assert text == builder.SYSTEM_INSTRUCTION.strip()


def test_user_payload_includes_prefs_and_candidates():
    prefs = UserPreferences(
        city="Bangalore",
        budget=500,
        cuisines=["Italian"],
        min_rating=4.0,
        additional_notes="family-friendly",
        top_n=3,
    )
    candidates = [
        RestaurantCandidate(
            id=10,
            name="Test Trattoria",
            city="Bangalore",
            cuisines=["Italian"],
            rating=4.2,
            votes=100,
            cost_for_two=600,
            cost_band="medium",
            rest_type="Casual Dining",
            neighborhood="Indiranagar",
        )
    ]
    payload = PromptBuilder().build_user_payload(prefs, candidates)
    assert payload["top_n"] == 3
    assert payload["user_preferences"]["budget"] == 500
    assert payload["user_preferences"]["budget_unit"] == "INR_cost_for_two_max"
    assert payload["user_preferences"]["locality"] is None
    assert payload["user_preferences"]["cuisines"] == ["Italian"]
    assert payload["candidates"][0]["id"] == 10
    assert "dish_liked" not in payload["candidates"][0]
    assert "cost_band" not in payload["candidates"][0]
    assert "votes" not in payload["candidates"][0]

    message = PromptBuilder().build_user_message(prefs, candidates)
    parsed = json.loads(message)
    assert parsed["task"] == PromptBuilder.USER_TASK
    assert parsed["candidates"][0]["name"] == "Test Trattoria"


def test_repair_message_embeds_original_task():
    builder = PromptBuilder()
    msg = builder.build_repair_message('{"top_n": 1}')
    assert builder.JSON_REPAIR_HINT in msg
    assert "valid JSON" in msg
    assert '{"top_n": 1}' in msg


def test_fallback_copy_lives_on_prompt_builder():
    builder = PromptBuilder()
    candidate = RestaurantCandidate(
        id=10,
        name="Test Trattoria",
        city="Bangalore",
        cuisines=["Italian"],
        rating=4.2,
        votes=120,
        cost_for_two=600,
        cost_band="medium",
        rest_type="Casual Dining",
        neighborhood="Indiranagar",
        dish_liked="pasta, tiramisu",
    )
    explanation = builder.build_catalog_explanation(candidate)
    assert "Test Trattoria" in explanation
    assert "Italian" in explanation
    items = [
        RankedRecommendation(
            rank=1,
            restaurant_id=10,
            name="Test Trattoria",
            cuisines_display="Italian",
            rating=4.2,
            estimated_cost_for_two=600,
            explanation=explanation,
        )
    ]
    summary = builder.build_filter_only_summary(items, [candidate])
    assert summary.startswith(builder.FILTER_ONLY_SUMMARY_PREFIX)
    assert "Test Trattoria" in summary
    assert builder.default_backfill_explanation() == builder.DEFAULT_BACKFILL_EXPLANATION
