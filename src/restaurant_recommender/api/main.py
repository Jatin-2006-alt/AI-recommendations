"""FastAPI application factory (Phases 4–6 backend)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from restaurant_recommender.api.routes import health, meta, recommend
from restaurant_recommender.runtime import cors_allow_credentials, cors_allow_origins


def _add_cors(app: FastAPI) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_allow_origins(),
        allow_credentials=cors_allow_credentials(),
        allow_methods=["*"],
        allow_headers=["*"],
    )


def create_app() -> FastAPI:
    app = FastAPI(
        title="Zest Restaurant Recommender API",
        description=(
            "Phases 1–6 backend: catalog retrieval + Gemini ranking/explanations + "
            "filter-only degrade. Pair with the Streamlit UI on :8501."
        ),
        version="0.6.0",
    )
    _add_cors(app)

    @app.get("/")
    def root() -> dict[str, object]:
        return {
            "service": "zest-restaurant-recommender",
            "version": "0.6.0",
            "docs": "/docs",
            "health": "/health",
            "endpoints": [
                "GET /health",
                "GET /api/v1/meta/cities",
                "GET /api/v1/meta/cuisines",
                "GET /api/v1/meta/localities",
                "POST /api/v1/recommend",
            ],
        }

    app.include_router(health.router)
    app.include_router(meta.router, prefix="/api/v1")
    app.include_router(recommend.router, prefix="/api/v1")
    return app


def create_streamlit_api() -> FastAPI:
    """FastAPI mounted at `/api` on the Streamlit host (`/api/v1/...`)."""
    app = FastAPI(
        title="Zest Restaurant Recommender API",
        description=(
            "Streamlit-hosted backend for the Vercel frontend: catalog retrieval + "
            "Gemini ranking/explanations + filter-only degrade."
        ),
        version="0.6.0",
    )
    _add_cors(app)
    app.include_router(health.router)
    app.include_router(meta.router, prefix="/v1")
    app.include_router(recommend.router, prefix="/v1")
    return app


app = create_app()
