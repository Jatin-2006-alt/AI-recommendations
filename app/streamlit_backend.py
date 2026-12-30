"""Streamlit Community Cloud entrypoint: UI plus FastAPI routes for Vercel."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.routing import Mount

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from restaurant_recommender.runtime import (  # noqa: E402
    cors_allow_credentials,
    cors_allow_origins,
    ensure_catalog,
    hydrate_runtime_env,
)

hydrate_runtime_env(ROOT)

import streamlit as st  # noqa: E402

from restaurant_recommender.api.main import create_streamlit_api  # noqa: E402

SCRIPT_PATH = Path(__file__).with_name("streamlit_app.py")
api = create_streamlit_api()


@asynccontextmanager
async def lifespan(_app: st.App):
    try:
        ensure_catalog()
    except Exception as exc:  # noqa: BLE001
        # Keep the process up so /api/health can report the missing catalog.
        print(f"Catalog bootstrap failed: {exc}")
    async with api.router.lifespan_context(api):
        yield


app = st.App(
    SCRIPT_PATH,
    lifespan=lifespan,
    routes=[Mount("/api", app=api)],
    middleware=[
        Middleware(
            CORSMiddleware,
            allow_origins=cors_allow_origins(),
            allow_credentials=cors_allow_credentials(),
            allow_methods=["*"],
            allow_headers=["*"],
        )
    ],
)
