#!/usr/bin/env python
"""
Live smoke checks for Gemini connectivity + recommendation quality.

Runs at most 4 end-to-end cases against the real catalog + Gemini API.
Does not print the API key.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from restaurant_recommender import config
from restaurant_recommender.catalog.models import UserPreferences
from restaurant_recommender.llm.client import GeminiClient, GeminiConfigError
from restaurant_recommender.llm.integration import IntegrationLayer


@dataclass
class Case:
    name: str
    prefs: UserPreferences


CASES = [
    Case(
        name="italian_medium_family",
        prefs=UserPreferences(
            city="Bangalore",
            budget=500,
            cuisines=["Italian"],
            min_rating=4.0,
            additional_notes="family-friendly",
            top_n=3,
            shortlist_k=15,
        ),
    ),
    Case(
        name="chinese_high_rating",
        prefs=UserPreferences(
            city="Bengaluru",  # alias → Bangalore
            budget=1200,
            cuisines=["Chinese"],
            min_rating=4.2,
            additional_notes="",
            top_n=3,
            shortlist_k=15,
        ),
    ),
    Case(
        name="south_indian_low_quick",
        prefs=UserPreferences(
            city="Bangalore",
            budget=300,
            cuisines=["South Indian"],
            min_rating=3.8,
            additional_notes="quick service",
            top_n=3,
            shortlist_k=15,
        ),
    ),
    Case(
        name="connectivity_ping",
        prefs=UserPreferences(
            city="Bangalore",
            budget=500,
            cuisines=["Cafe"],
            min_rating=4.0,
            additional_notes="casual",
            top_n=2,
            shortlist_k=10,
        ),
    ),
]


def _quality_checks(case: Case, result) -> list[str]:
    issues: list[str] = []
    if result.empty:
        issues.append("empty result")
        return issues
    if not result.summary or len(result.summary.strip()) < 20:
        issues.append("summary too short / missing")
    if not result.items:
        issues.append("no ranked items")
        return issues
    if len(result.items) > case.prefs.top_n:
        issues.append(f"too many items: {len(result.items)} > {case.prefs.top_n}")

    for item in result.items:
        if not item.explanation or len(item.explanation.strip()) < 15:
            issues.append(f"weak explanation for id={item.restaurant_id}")
        if case.prefs.cuisines:
            hay = item.cuisines_display.lower()
            if not any(c.lower() in hay for c in case.prefs.cuisines):
                # Not always fatal (fallback may drop cuisine), but flag it.
                issues.append(
                    f"cuisine mismatch warning for {item.name}: {item.cuisines_display}"
                )
        if case.prefs.min_rating > 0 and item.rating is not None:
            if item.rating + 1e-6 < case.prefs.min_rating:
                issues.append(
                    f"rating {item.rating} below min_rating {case.prefs.min_rating} for {item.name}"
                )
    return issues


def main() -> int:
    print("=== Live Gemini smoke (max 4 cases) ===")
    print(f"model={config.GEMINI_MODEL}")
    print(f"api_key_loaded={bool(config.GEMINI_API_KEY)} (value not shown)")

    if not config.GEMINI_API_KEY:
        print(
            "FAIL: GEMINI_API_KEY not loaded. Save restaurant-recommender/.env "
            "with GEMINI_API_KEY=... then re-run."
        )
        return 2

    def _with_retries(label: str, fn, attempts: int = 4):
        last_exc: Exception | None = None
        for attempt in range(1, attempts + 1):
            try:
                return fn()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                msg = str(exc)
                retryable = any(
                    token in msg
                    for token in ("503", "UNAVAILABLE", "high demand", "RESOURCE_EXHAUSTED", "429")
                )
                print(f"{label} attempt={attempt} failed: {type(exc).__name__}: {msg.splitlines()[0][:180]}")
                if not retryable or attempt == attempts:
                    break
                time.sleep(4 * attempt)
        assert last_exc is not None
        raise last_exc

    # Connectivity ping via a tiny direct generate first
    try:
        client = GeminiClient()

        def _ping():
            return client.generate(
                system_instruction=(
                    'Reply with JSON only: {"summary":"pong","rankings":[]}'
                ),
                user_message='Return {"summary":"pong","rankings":[]}',
            )

        ping = _with_retries("connectivity", _ping)
        print(f"connectivity_ping_ok=True chars={len(ping)}")
    except GeminiConfigError as exc:
        print(f"FAIL config: {exc}")
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL connectivity: {type(exc).__name__}: {exc}")
        return 1

    layer = IntegrationLayer()
    passed = 0
    failed = 0
    reports: list[dict] = []

    for case in CASES[:4]:
        print(f"\n--- CASE: {case.name} ---")
        started = time.perf_counter()
        try:
            result = _with_retries(case.name, lambda: layer.rank(case.prefs))
            elapsed = time.perf_counter() - started
            issues = _quality_checks(case, result)
            # Cuisine mismatch after fallback is a soft warning, not hard fail
            hard = [
                i
                for i in issues
                if not i.startswith("cuisine mismatch")
            ]
            soft = [i for i in issues if i.startswith("cuisine mismatch")]
            ok = not result.empty and not hard
            status = "PASS" if ok else "FAIL"
            if ok:
                passed += 1
            else:
                failed += 1

            preview = [
                {
                    "rank": item.rank,
                    "name": item.name,
                    "rating": item.rating,
                    "cost": item.estimated_cost_for_two,
                    "cuisines": item.cuisines_display,
                    "explanation": item.explanation[:160],
                }
                for item in result.items[:3]
            ]
            report = {
                "case": case.name,
                "status": status,
                "elapsed_sec": round(elapsed, 2),
                "summary": (result.summary or "")[:240],
                "warnings": result.warnings,
                "hard_issues": hard,
                "soft_issues": soft,
                "items": preview,
            }
            reports.append(report)
            print(json.dumps(report, indent=2, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            failed += 1
            report = {
                "case": case.name,
                "status": "FAIL",
                "error": f"{type(exc).__name__}: {exc}",
            }
            reports.append(report)
            print(json.dumps(report, indent=2, ensure_ascii=False))

    print("\n=== SUMMARY ===")
    print(json.dumps({"passed": passed, "failed": failed, "total": passed + failed}, indent=2))
    out = ROOT / "data" / "live_gemini_smoke_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())