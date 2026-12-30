"""Zest Streamlit UI — end-to-end preference → recommend → display."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

from restaurant_recommender.runtime import ensure_catalog, hydrate_runtime_env  # noqa: E402

hydrate_runtime_env(ROOT)

from restaurant_recommender.catalog.models import (  # noqa: E402
    CuisineMatch,
    RecommendationResponse,
    UserPreferences,
)
from restaurant_recommender.catalog.repository import RestaurantRepository  # noqa: E402
from restaurant_recommender.config import (  # noqa: E402
    DEFAULT_BUDGET_INR,
    DEFAULT_CITY,
    DEFAULT_TOP_N,
    FETCH_TOP_N,
    SHORTLIST_K,
)

INITIAL_VISIBLE = int(DEFAULT_TOP_N)
VIEW_MORE_STEP = 5
from restaurant_recommender.retrieval.filters import relax_min_rating  # noqa: E402
from restaurant_recommender.services.recommend import RecommendationEngine  # noqa: E402

st.set_page_config(
    page_title="Zest — Restaurant picks",
    page_icon="Z",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Source+Sans+3:wght@400;600;700&display=swap');
html, body, [class*="css"] { font-family: "Source Sans 3", sans-serif; }
.stApp {
  background:
    radial-gradient(1100px 480px at 8% -8%, rgba(201, 122, 58, 0.2), transparent 55%),
    linear-gradient(180deg, #1a1f1c 0%, #121612 50%, #0e120f 100%);
  color: #f3efe7;
}
section[data-testid="stSidebar"] {
  background: #161b17;
  border-right: 1px solid rgba(243, 239, 231, 0.08);
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] .stMarkdown,
.stApp label,
.stApp [data-testid="stWidgetLabel"],
.stApp [data-testid="stWidgetLabel"] p,
.stApp [data-testid="stWidgetLabel"] span,
.stApp .stRadio label,
.stApp .stSelectbox label,
.stApp .stMultiSelect label,
.stApp .stSlider label,
.stApp .stTextInput label,
.stApp .stNumberInput label,
.stApp [data-baseweb="radio"] label,
.stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] li,
.stApp [data-testid="stCaptionContainer"],
.stApp [data-testid="stInfo"],
.stApp [data-testid="stMetricLabel"],
.stApp [data-testid="stExpander"] summary {
  color: #f7f2ea !important;
  opacity: 1 !important;
}
.stApp [data-testid="stWidgetLabel"] p {
  font-weight: 600 !important;
}
.stApp .stCaption, .stApp small {
  color: #e2d6c4 !important;
}
.brand {
  font-family: "Fraunces", serif;
  font-size: clamp(2.4rem, 5vw, 3.2rem);
  line-height: 1.05;
  margin: 0;
  color: #f7f1e6;
  letter-spacing: -0.02em;
}
.tagline { color: #e8dcc8; font-size: 1.05rem; margin: 0.4rem 0 1.1rem; }
.summary-box, .filters-box, .card {
  background: rgba(255, 255, 255, 0.045);
  border: 1px solid rgba(243, 239, 231, 0.1);
  border-radius: 14px;
  padding: 1rem 1.1rem;
  margin-bottom: 0.85rem;
  color: #f7f2ea;
}
.summary-box {
  border-left: 4px solid #c97a3a;
  border-color: rgba(201, 122, 58, 0.35);
}
.rank {
  display: inline-block;
  background: #c97a3a;
  color: #141814;
  font-weight: 700;
  border-radius: 999px;
  padding: 0.15rem 0.65rem;
  margin-right: 0.5rem;
  font-size: 0.85rem;
}
.meta { color: #e2d6c4; font-size: 0.95rem; margin: 0.3rem 0 0.55rem; }
.explain { color: #f3efe7; line-height: 1.45; }
.stButton > button {
  background: #c97a3a !important;
  color: #141814 !important;
  border: none !important;
  font-weight: 700 !important;
}
a.zomato-btn {
  display: inline-block;
  margin: 0.15rem 0 0.85rem;
  padding: 0.55rem 1rem;
  background: #c97a3a;
  color: #141814 !important;
  font-weight: 700;
  text-decoration: none !important;
  border-radius: 10px;
  border: 1px solid rgba(243, 239, 231, 0.25);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
}
a.zomato-btn:hover {
  background: #db8b48;
  color: #0f120f !important;
}
</style>
"""


@st.cache_resource
def get_repo() -> RestaurantRepository:
    ensure_catalog()
    repo = RestaurantRepository()
    if not repo.db_path.exists():
        raise FileNotFoundError(
            f"Catalog DB not found at {repo.db_path}. "
            "Commit data/catalog.db or run scripts/ingest.py."
        )
    return repo


@st.cache_resource
def get_engine() -> RecommendationEngine:
    return RecommendationEngine(repository=get_repo())


@st.cache_resource
def get_fast_engine() -> RecommendationEngine:
    """Catalog-only path for instant first paint."""
    return RecommendationEngine(repository=get_repo(), retrieval_only=True)


def recommend_local(prefs: UserPreferences, *, retrieval_only: bool = False) -> RecommendationResponse:
    engine = get_fast_engine() if retrieval_only else get_engine()
    return engine.recommend(prefs)


def recommend_api(prefs: UserPreferences, api_url: str) -> RecommendationResponse:
    url = api_url.rstrip("/") + "/api/v1/recommend"
    # Keep API client timeout aligned with Gemini budget + overhead.
    with httpx.Client(timeout=20.0) as client:
        response = client.post(url, json=prefs.model_dump(mode="json"))
        response.raise_for_status()
        return RecommendationResponse.model_validate(response.json())


def _run_recommend(
    prefs: UserPreferences,
    *,
    retrieval_only: bool = False,
) -> RecommendationResponse:
    """Use local engine by default; optional hidden API mode for developers."""
    mode = st.session_state.get("backend_mode", "local")
    url = st.session_state.get("api_url", "http://127.0.0.1:8000")
    if mode == "api" and not retrieval_only:
        try:
            return recommend_api(prefs, url)
        except Exception:
            return recommend_local(prefs, retrieval_only=False)
    return recommend_local(prefs, retrieval_only=retrieval_only)


def _recommend_progressive(prefs: UserPreferences) -> RecommendationResponse:
    """Fetch quickly, then upgrade with Gemini when available — no status chrome."""
    with st.spinner("Finding restaurants…"):
        quick = _run_recommend(prefs, retrieval_only=True)
        try:
            polished = _run_recommend(prefs, retrieval_only=False)
        except Exception:  # noqa: BLE001
            return quick
        if polished.mode == "gemini" and polished.items:
            return polished
        return quick if quick.items else polished


def render_results(result: RecommendationResponse, *, visible_count: int) -> None:
    if result.filters_applied:
        city = result.filters_applied.get("city", "")
        localities = result.filters_applied.get("localities") or []
        if isinstance(localities, list) and localities:
            locality = ", ".join(str(item) for item in localities)
        else:
            locality = result.filters_applied.get("locality") or "Anywhere"
        budget = result.filters_applied.get("budget", "")
        cuisines = result.filters_applied.get("cuisines") or []
        if isinstance(cuisines, list):
            cuisine_text = ", ".join(str(c) for c in cuisines) or "Any"
        else:
            cuisine_text = str(cuisines)
        min_rating = result.filters_applied.get("min_rating", "")
        st.markdown(
            f'<div class="filters-box"><strong>Based on</strong><br>'
            f"{city} · {locality} · up to ₹{budget} for two · {cuisine_text} · "
            f"min rating {min_rating}</div>",
            unsafe_allow_html=True,
        )

    for warning in result.warnings:
        lowered = warning.lower()
        # Hide technical degrade / LLM messaging from end users.
        if "filter-only" in lowered or "llm" in lowered or "gemini" in lowered:
            continue
        if "widened" in lowered or "relaxed" in lowered or "loosened" in lowered:
            st.warning("We loosened a few filters to find more restaurants for you.")
        else:
            st.warning(warning)

    if result.empty:
        st.error(result.empty_message or "No restaurants matched your preferences.")
        return

    if result.summary:
        st.markdown(
            f'<div class="summary-box"><strong>Why these picks</strong><br>{result.summary}</div>',
            unsafe_allow_html=True,
        )

    visible_items = result.items[: max(0, visible_count)]
    for item in visible_items:
        cost = (
            f"₹{item.estimated_cost_for_two} for two"
            if item.estimated_cost_for_two is not None
            else "Cost n/a"
        )
        rating = f"★ {item.rating:.1f}" if item.rating is not None else "★ n/a"
        place = item.neighborhood or ""
        st.markdown(
            f"""
            <div class="card">
              <div><span class="rank">#{item.rank}</span>
              <strong style="font-size:1.15rem">{item.name}</strong></div>
              <div class="meta">{item.cuisines_display} · {rating} · {cost}
              {" · " + place if place else ""}</div>
              <div class="explain">{item.explanation}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if item.url:
            st.markdown(
                f'<a class="zomato-btn" href="{item.url}" target="_blank" '
                f'rel="noopener noreferrer">Open on Zomato</a>',
                unsafe_allow_html=True,
            )

    remaining = len(result.items) - len(visible_items)
    if remaining > 0:
        st.caption(f"Showing {len(visible_items)} of {len(result.items)} matches.")
        if st.button("View more", use_container_width=True):
            st.session_state.visible_count = min(
                len(result.items),
                len(visible_items) + VIEW_MORE_STEP,
            )
            st.rerun()
    elif result.items:
        st.caption(f"Showing all {len(result.items)} matches.")


@st.dialog("Few matches — lower the rating?")
def lower_rating_dialog(prefs: UserPreferences, match_count: int) -> None:
    relaxed = relax_min_rating(prefs.min_rating)
    st.write(
        f"Only **{match_count}** restaurant(s) matched at rating ≥ **{prefs.min_rating:.1f}**."
    )
    st.write(
        f"Include places rated as low as **{relaxed:.1f}** to surface more options?"
    )
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Yes, include lower ratings", type="primary", use_container_width=True):
            widened = prefs.model_copy(update={"min_rating": relaxed})
            with st.spinner("Searching with a slightly lower rating…"):
                try:
                    # Prefer fast catalog path inside the dialog; AI can refine on next search.
                    result = _run_recommend(widened, retrieval_only=True)
                except Exception as exc:  # noqa: BLE001
                    st.error("Could not re-run the search right now.")
                    st.caption(str(exc))
                    return
            st.session_state.last_result = result
            st.session_state.last_prefs = widened
            st.session_state.visible_count = INITIAL_VISIBLE
            st.session_state.rating_dialog_shown_for = (
                prefs.city,
                tuple(prefs.localities),
                prefs.budget,
                tuple(prefs.cuisines),
                relaxed,
            )
            st.rerun()
    with col_b:
        if st.button("Keep current results", use_container_width=True):
            st.session_state.rating_dialog_shown_for = (
                prefs.city,
                tuple(prefs.localities),
                prefs.budget,
                tuple(prefs.cuisines),
                prefs.min_rating,
            )
            st.rerun()


def _is_sparse(result: RecommendationResponse, prefs: UserPreferences) -> bool:
    if result.empty:
        return True
    return len(result.items) < max(2, prefs.top_n // 2)


def main() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    if "history" not in st.session_state:
        st.session_state.history = []
    if "backend_mode" not in st.session_state:
        st.session_state.backend_mode = "local"
    if "api_url" not in st.session_state:
        st.session_state.api_url = "http://127.0.0.1:8000"
    if "rating_dialog_shown_for" not in st.session_state:
        st.session_state.rating_dialog_shown_for = None
    if "visible_count" not in st.session_state:
        st.session_state.visible_count = INITIAL_VISIBLE

    st.markdown('<p class="brand">Zest</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="tagline">Tell us what you feel like eating — we will pick restaurants '
        "and explain why they fit.</p>",
        unsafe_allow_html=True,
    )

    city = DEFAULT_CITY
    try:
        repo = get_repo()
        cuisine_options = sorted(repo.list_cuisines(city=city))
        locality_options = repo.list_localities(city=city)
    except Exception as exc:  # noqa: BLE001
        st.error(
            "Restaurant catalog is unavailable on this host. "
            "The deployed app needs data/catalog.db in the GitHub repo."
        )
        st.caption(str(exc))
        return

    with st.sidebar:
        st.header("Your preferences")

        st.markdown(f"**City:** {city}")
        localities = st.multiselect(
            "Localities (optional)",
            options=locality_options,
            default=[],
            placeholder="Anywhere in Bangalore — or pick one or more",
            help="Neighborhoods from the restaurant catalog (e.g. Jayanagar, Whitefield).",
        )

        budget = st.number_input(
            "Max budget for two (₹)",
            min_value=50,
            max_value=20000,
            value=int(DEFAULT_BUDGET_INR),
            step=50,
            help="We keep restaurants whose estimated cost for two is at or under this amount.",
        )

        st.subheader("Food preferences")
        cuisines = st.multiselect(
            "Cuisines (optional)",
            options=cuisine_options,
            default=[],
            placeholder="Any cuisine — or pick one or more",
        )
        must_have_all = False
        if cuisines:
            must_have_all = st.checkbox(
                "Must include every cuisine I selected",
                value=False,
            )
        min_rating = st.slider(
            "Minimum rating",
            0.0,
            5.0,
            4.0,
            0.1,
        )
        notes = st.text_input(
            "Anything else?",
            value="",
            placeholder="e.g. family-friendly, quick service",
        )

        run = st.button("Find restaurants", type="primary", use_container_width=True)

        with st.expander("Advanced settings", expanded=False):
            st.caption("Optional. Leave as-is unless you are developing the app.")
            use_api = st.toggle(
                "Use separate API server",
                value=st.session_state.backend_mode == "api",
            )
            api_url = st.text_input(
                "API address",
                value=st.session_state.api_url,
                disabled=not use_api,
            )
            st.session_state.backend_mode = "api" if use_api else "local"
            st.session_state.api_url = api_url or "http://127.0.0.1:8000"

    if st.session_state.history:
        with st.expander("Recent searches"):
            for row in reversed(st.session_state.history[-5:]):
                place = row.get("locality") or "Anywhere"
                st.write(
                    f"{row['city']} · {place} · ₹{row['budget']} for two · "
                    f"{', '.join(row['cuisines']) or 'Any'} → {row['count']} suggestions"
                )

    if not run and "last_result" not in st.session_state:
        st.info(
            "Set your preferences on the left (cuisine is optional), then tap **Find restaurants**."
        )
        return

    if run:
        prefs = UserPreferences(
            city=city,
            localities=localities,
            budget=int(budget),
            cuisines=cuisines,
            cuisine_match=CuisineMatch.ALL if must_have_all else CuisineMatch.ANY,
            min_rating=float(min_rating),
            additional_notes=notes,
            top_n=int(FETCH_TOP_N),
            shortlist_k=int(SHORTLIST_K),
        )
        st.session_state.visible_count = INITIAL_VISIBLE
        st.session_state.rating_dialog_shown_for = None
        try:
            # Catalog first (fast), then AI ranking when available.
            result = _recommend_progressive(prefs)
        except Exception as exc:  # noqa: BLE001
            st.error("Something went wrong while searching. Please try again.")
            st.caption(str(exc))
            return
        st.session_state.last_result = result
        st.session_state.last_prefs = prefs
        st.session_state.history.append(
            {
                "city": prefs.city,
                "locality": ", ".join(prefs.localities) if prefs.localities else "Anywhere",
                "budget": prefs.budget,
                "cuisines": list(prefs.cuisines),
                "count": len(result.items),
                "mode": result.mode,
            }
        )

    result = st.session_state.get("last_result")
    prefs = st.session_state.get("last_prefs")
    if result is None or prefs is None:
        return

    render_results(result, visible_count=int(st.session_state.visible_count))

    dialog_key = (
        prefs.city,
        tuple(prefs.localities),
        prefs.budget,
        tuple(prefs.cuisines),
        prefs.min_rating,
    )
    can_relax = prefs.min_rating > 0 and relax_min_rating(prefs.min_rating) < prefs.min_rating
    if (
        _is_sparse(result, prefs)
        and can_relax
        and st.session_state.rating_dialog_shown_for != dialog_key
    ):
        lower_rating_dialog(prefs, len(result.items))


if __name__ == "__main__":
    main()
