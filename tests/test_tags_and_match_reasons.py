from restaurant_recommender.catalog.models import RestaurantCandidate, UserPreferences
from restaurant_recommender.retrieval.match_reasons import build_match_reasons
from restaurant_recommender.retrieval.tags import extract_preference_keywords


def test_notes_expand_to_family_and_outdoor_tags():
    keywords = extract_preference_keywords(
        "family-friendly place with outdoor seating; dine-in preferred"
    )
    assert "family" in keywords
    assert "outdoor" in keywords
    assert "dine-in" not in keywords
    assert "preferred" not in keywords


def test_match_reasons_cover_cuisine_budget_rating():
    prefs = UserPreferences(
        city="Bangalore",
        localities=["Indiranagar"],
        budget=800,
        cuisines=["Italian"],
        min_rating=4.0,
        additional_notes="family-friendly",
    )
    candidate = RestaurantCandidate(
        id=1,
        name="Mid Italian Cafe",
        city="Bangalore",
        neighborhood="Indiranagar",
        cuisines=["Italian", "Cafe"],
        rating=4.5,
        cost_for_two=700,
        rest_type="Cafe, Casual Dining, Family",
        dish_liked="Pizza",
    )
    reasons = build_match_reasons(prefs, candidate, limit=5)
    joined = " | ".join(reasons).lower()
    assert "italian" in joined
    assert "under ₹800" in joined
    assert "4.5" in joined
    assert "indiranagar" in joined
    assert "family" in joined
