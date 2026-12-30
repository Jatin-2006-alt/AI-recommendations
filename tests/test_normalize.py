import pandas as pd

from restaurant_recommender.ingest.normalize import (
    extract_metro_city,
    normalize_city,
    normalize_raw_frame,
    parse_cost,
    parse_rating,
    parse_votes,
    split_cuisines,
)


def test_parse_rating_variants():
    assert parse_rating("4.1/5") == 4.1
    assert parse_rating("NEW") is None
    assert parse_rating("-") is None
    assert parse_rating(None) is None


def test_parse_cost_strips_commas():
    assert parse_cost("1,200") == 1200
    assert parse_cost("800") == 800
    assert parse_cost(None) is None


def test_parse_votes():
    assert parse_votes("2,556") == 2556
    assert parse_votes(10) == 10
    assert parse_votes(None) == 0


def test_normalize_city_aliases():
    assert normalize_city("bengaluru") == "Bangalore"
    assert normalize_city("Bangalore") == "Bangalore"


def test_extract_metro_city_from_address():
    assert (
        extract_metro_city("942, 21st Main Road, Banashankari, Bangalore", "Banashankari")
        == "Bangalore"
    )
    assert extract_metro_city("Some street, Bengaluru", "BTM") == "Bangalore"


def test_split_cuisines_dedupes():
    assert split_cuisines("Italian, Chinese, italian") == ["Italian", "Chinese"]


def test_normalize_raw_frame_maps_hf_columns():
    raw = pd.DataFrame(
        [
            {
                "name": "Onesta",
                "listed_in(city)": "Banashankari",
                "location": "Banashankari",
                "address": "2469, 3rd Floor, Banashankari, Bangalore",
                "rate": "4.6/5",
                "votes": 2556,
                "approx_cost(for two people)": "600",
                "cuisines": "Pizza, Cafe, Italian",
                "rest_type": "Casual Dining, Cafe",
                "online_order": "Yes",
                "book_table": "Yes",
                "url": "https://example.com/onesta",
                "dish_liked": "Farmhouse Pizza",
            },
            {
                "name": "Onesta",
                "listed_in(city)": "Banashankari",
                "location": "Banashankari",
                "address": "duplicate row, Bangalore",
                "rate": "4.0/5",
                "votes": 10,
                "approx_cost(for two people)": "600",
                "cuisines": "Italian",
                "rest_type": "Cafe",
                "online_order": "No",
                "book_table": "No",
                "url": "https://example.com/onesta-dup",
                "dish_liked": None,
            },
        ]
    )

    frame = normalize_raw_frame(raw)
    assert len(frame) == 1
    row = frame.iloc[0]
    assert row["name"] == "Onesta"
    assert row["city"] == "Bangalore"
    assert row["neighborhood"] == "Banashankari"
    assert row["listed_in_city"] == "Banashankari"
    assert row["rating"] == 4.6
    assert row["votes"] == 2556
    assert row["cost_for_two"] == 600
    assert row["cuisines"] == ["Pizza", "Cafe", "Italian"]
    assert bool(row["usable"]) is True