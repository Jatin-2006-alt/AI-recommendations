"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { RestaurantCard } from "@/components/RestaurantCard";
import { SiteHeader } from "@/components/SiteHeader";
import { recommend } from "@/lib/api";
import {
  loadPreferences,
  prefsFromSearchParams,
  resultsHref,
  savePreferences,
} from "@/lib/prefs-storage";
import { clearLocality, relaxMinRating, widenBudget } from "@/lib/relax";
import { assignUniqueImages } from "@/lib/restaurant-images";
import {
  DEFAULT_PREFERENCES,
  type PreferenceState,
  type RecommendationResponse,
} from "@/lib/types";

const INITIAL_VISIBLE = 5;
const STEP = 5;
const SPARSE_THRESHOLD = 3;

export default function ResultsPage() {
  const router = useRouter();
  const [prefs, setPrefs] = useState<PreferenceState>(DEFAULT_PREFERENCES);
  const [result, setResult] = useState<RecommendationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [visible, setVisible] = useState(INITIAL_VISIBLE);
  const [copied, setCopied] = useState(false);

  const runSearch = useCallback(async (nextPrefs: PreferenceState) => {
    setPrefs(nextPrefs);
    savePreferences(nextPrefs);
    setLoading(true);
    setError(null);
    try {
      const data = await recommend(nextPrefs, 12);
      setResult(data);
      setVisible(INITIAL_VISIBLE);
      if (typeof window !== "undefined") {
        window.history.replaceState(null, "", resultsHref(nextPrefs));
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load recommendations. Is the API running on :8000?",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const fromUrl = prefsFromSearchParams(
      new URLSearchParams(window.location.search),
    );
    const initial = fromUrl ?? loadPreferences();
    void runSearch(initial);
  }, [runSearch]);

  const diningLabel =
    prefs.diningMode === "both"
      ? "Dine-in & Delivery"
      : prefs.diningMode === "dine-in"
        ? "Dine-in"
        : "Delivery";

  const headlinePlace =
    prefs.localities.length === 0
      ? "Bangalore"
      : prefs.localities.length === 1
        ? prefs.localities[0]
        : prefs.localities.length === 2
          ? prefs.localities.join(" & ")
          : `${prefs.localities[0]} +${prefs.localities.length - 1} areas`;
  const headerLocality =
    prefs.localities.length === 0
      ? "Bangalore"
      : prefs.localities.length <= 2
        ? prefs.localities.join(", ")
        : `${prefs.localities.slice(0, 2).join(", ")} +${prefs.localities.length - 2}`;
  const items = result?.items ?? [];
  const imageById = useMemo(
    () =>
      assignUniqueImages(
        items.map((item) => ({
          restaurantId: item.restaurant_id,
          name: item.name,
          cuisinesDisplay: item.cuisines_display,
          dishLiked: item.dish_liked,
          neighborhood: item.neighborhood,
          rank: item.rank,
        })),
      ),
    [items],
  );
  const visibleItems = items.slice(0, visible);
  const remaining = Math.max(0, items.length - visibleItems.length);
  const isSparse =
    !loading && !!result && !result.empty && items.length > 0 && items.length < SPARSE_THRESHOLD;
  const showRecovery =
    !loading &&
    !!result &&
    (result.empty || isSparse) &&
    (prefs.minRating > 0 || prefs.localities.length > 0 || prefs.budgetMax < 5000);

  const filterChips = useMemo(() => {
    const chips = [...prefs.cuisines];
    if (prefs.localities.length === 1) chips.push(prefs.localities[0]);
    if (prefs.localities.length > 1) chips.push(`${prefs.localities.length} areas`);
    chips.push(prefs.budgetLabel);
    if (prefs.minRating > 0) chips.push(`≥ ${prefs.minRating.toFixed(1)}★`);
    return chips;
  }, [prefs.budgetLabel, prefs.cuisines, prefs.localities, prefs.minRating]);

  async function copyShareLink() {
    const url = `${window.location.origin}${resultsHref(prefs)}`;
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader
        locality={headerLocality}
        showBack
        showEdit
      />

      <main className="mx-auto flex w-full max-w-[1200px] flex-1 flex-col gap-gutter-lg px-gutter-lg py-gutter-xl">
        <section className="flex flex-col justify-between gap-gutter-md md:flex-row md:items-end">
          <div className="flex flex-col gap-1">
            <div className="flex flex-wrap items-center gap-gutter-sm">
              <h1 className="font-headline text-headline-lg text-light-on-surface">
                Recommended restaurants in {headlinePlace}
              </h1>
              {!loading && result && !result.empty ? (
                <span
                  className={`rounded-full px-3 py-1 font-body text-label-sm ${
                    result.mode === "gemini"
                      ? "bg-light-tertiary-container text-light-on-tertiary-container"
                      : "bg-light-surface-container text-light-on-surface-variant"
                  }`}
                >
                  {result.mode === "gemini" ? "AI ranked" : "Catalog ranked"}
                </span>
              ) : null}
            </div>
            <p className="font-body text-body-md tabular-nums text-light-on-surface-variant">
              {loading
                ? "Finding places that match your taste…"
                : result?.empty
                  ? result.empty_message || "No matches for these preferences."
                  : `${items.length} curated matches for ${prefs.budgetLabel} for two · ${diningLabel}`}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-gutter-sm">
            {filterChips.map((chip) => (
              <span
                key={chip}
                className="inline-flex items-center gap-1 rounded-full border border-light-outline-variant bg-light-surface-container px-3 py-1.5 font-body text-label-sm text-light-on-surface"
              >
                {chip}
              </span>
            ))}
            <button
              type="button"
              onClick={() => void copyShareLink()}
              className="inline-flex items-center rounded-full border border-light-outline-variant bg-light-surface-container-lowest px-3 py-1.5 font-body text-label-sm text-light-primary hover:border-light-primary"
            >
              {copied ? "Link copied" : "Share search"}
            </button>
          </div>
        </section>

        {showRecovery ? (
          <div className="rounded-lg border border-warning/30 bg-light-surface-container-low p-gutter-md">
            <p className="font-body text-body-md text-light-on-surface">
              {result?.empty
                ? "No exact matches. Loosen one preference to see more places."
                : `Only ${items.length} match${items.length === 1 ? "" : "es"}. Widen the search for more options.`}
            </p>
            <div className="mt-3 flex flex-wrap gap-gutter-sm">
              {prefs.minRating > 0 ? (
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void runSearch(relaxMinRating(prefs))}
                  className="rounded-md bg-light-primary px-gutter-md py-2 font-body text-label-lg text-light-on-primary hover:bg-light-primary-container disabled:opacity-60"
                >
                  Lower min rating to{" "}
                  {Math.max(3, Math.round((prefs.minRating - 0.5) * 10) / 10).toFixed(1)}★
                </button>
              ) : null}
              {prefs.budgetMax < 5000 ? (
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void runSearch(widenBudget(prefs))}
                  className="rounded-md border border-light-outline-variant bg-light-surface-container-lowest px-gutter-md py-2 font-body text-label-lg text-light-on-surface hover:border-light-primary disabled:opacity-60"
                >
                  Raise budget
                </button>
              ) : null}
              {prefs.localities.length ? (
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => void runSearch(clearLocality(prefs))}
                  className="rounded-md border border-light-outline-variant bg-light-surface-container-lowest px-gutter-md py-2 font-body text-label-lg text-light-on-surface hover:border-light-primary disabled:opacity-60"
                >
                  Search all Bangalore
                </button>
              ) : null}
              <button
                type="button"
                onClick={() => router.push(`/preferences${window.location.search}`)}
                className="rounded-md border border-light-outline-variant bg-light-surface-container-lowest px-gutter-md py-2 font-body text-label-lg text-light-on-surface hover:border-light-primary"
              >
                Edit preferences
              </button>
            </div>
          </div>
        ) : null}

        {error ? (
          <div className="rounded-lg border border-light-error-container bg-light-error-container/40 p-gutter-md">
            <p className="font-body text-body-md text-light-error">{error}</p>
            <p className="mt-2 font-body text-body-md text-light-on-surface-variant">
              Start the FastAPI backend (`scripts/run_api.py`) then refresh this
              page.
            </p>
            <Link
              href="/preferences"
              className="mt-3 inline-flex font-body text-label-lg text-light-primary hover:underline"
            >
              Back to preferences
            </Link>
          </div>
        ) : null}

        {loading ? (
          <div className="grid grid-cols-1 gap-gutter-lg md:grid-cols-2">
            {Array.from({ length: 4 }).map((_, i) => (
              <div
                key={i}
                className="h-80 animate-pulse rounded-lg border border-light-outline-variant bg-light-surface-container"
              />
            ))}
          </div>
        ) : null}

        {!loading && result && !result.empty ? (
          <>
            {result.summary ? (
              <p className="rounded-lg border border-light-outline-variant bg-light-surface-container-lowest p-gutter-md font-body text-body-md text-light-on-surface">
                {result.summary}
              </p>
            ) : null}

            <section className="grid grid-cols-1 items-stretch gap-gutter-lg md:grid-cols-2">
              {visibleItems.map((item) => (
                <RestaurantCard
                  key={`${item.restaurant_id}-${item.rank}`}
                  item={item}
                  diningLabel={diningLabel}
                  imageUrl={
                    imageById.get(item.restaurant_id) ||
                    "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?auto=format&fit=crop&w=900&h=600&q=80"
                  }
                />
              ))}
            </section>

            {remaining > 0 ? (
              <div className="flex flex-col items-center gap-2 py-gutter-md">
                <p className="font-body text-body-md text-light-on-surface-variant">
                  Showing {visibleItems.length} of {items.length} matches
                </p>
                <button
                  type="button"
                  onClick={() =>
                    setVisible((v) => Math.min(items.length, v + STEP))
                  }
                  className="inline-flex items-center justify-center rounded-md bg-light-primary px-gutter-lg py-3 font-body text-label-lg text-light-on-primary hover:bg-light-primary-container"
                >
                  View more
                </button>
              </div>
            ) : items.length > 0 ? (
              <p className="pb-gutter-md text-center font-body text-body-md text-light-on-surface-variant">
                Showing all {items.length} matches
              </p>
            ) : null}
          </>
        ) : null}

        {!loading && result?.empty && !showRecovery ? (
          <div className="rounded-lg border border-light-outline-variant bg-light-surface-container-lowest p-gutter-lg">
            <p className="font-body text-body-lg text-light-on-surface">
              {result.empty_message || "No restaurants matched."}
            </p>
            <Link
              href="/preferences"
              className="mt-4 inline-flex rounded-md bg-light-primary px-gutter-lg py-3 font-body text-label-lg text-light-on-primary"
            >
              Edit preferences
            </Link>
          </div>
        ) : null}
      </main>
    </div>
  );
}
