"use client";

import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { useRouter } from "next/navigation";
import { Chip } from "@/components/Chip";
import { Icon } from "@/components/Icon";
import { SiteHeader } from "@/components/SiteHeader";
import { fetchCuisines, fetchLocalities } from "@/lib/api";
import { applyOccasion, OCCASION_PRESETS } from "@/lib/occasions";
import {
  loadPreferences,
  prefsFromSearchParams,
  resultsHref,
  savePreferences,
} from "@/lib/prefs-storage";
import {
  BUDGET_BANDS,
  DEFAULT_PREFERENCES,
  FEATURED_CUISINES,
  FEATURED_LOCALITIES,
  type DiningMode,
  type PreferenceState,
} from "@/lib/types";

const MODE_OPTIONS: {
  id: DiningMode;
  title: string;
  subtitle: string;
  icon: string;
}[] = [
  {
    id: "dine-in",
    title: "Dine-in",
    subtitle: "Tables & ambiance",
    icon: "table_restaurant",
  },
  {
    id: "delivery",
    title: "Delivery",
    subtitle: "Fast doorstep arrival",
    icon: "delivery_dining",
  },
  {
    id: "both",
    title: "Both",
    subtitle: "Dine-in & delivery",
    icon: "verified",
  },
];

export default function PreferencesPage() {
  const router = useRouter();
  const [prefs, setPrefs] = useState<PreferenceState>(DEFAULT_PREFERENCES);
  const [activeOccasion, setActiveOccasion] = useState<string | null>(null);
  const [localities, setLocalities] = useState<string[]>(FEATURED_LOCALITIES);
  const [cuisines, setCuisines] = useState<string[]>(FEATURED_CUISINES);
  const [localityQuery, setLocalityQuery] = useState("");
  const [metaError, setMetaError] = useState<string | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const fromUrl = prefsFromSearchParams(
      new URLSearchParams(window.location.search),
    );
    const initial = fromUrl ?? loadPreferences();
    setPrefs(initial);
    savePreferences(initial);
    setHydrated(true);
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [locs, cuisineList] = await Promise.all([
          fetchLocalities("Bangalore"),
          fetchCuisines("Bangalore"),
        ]);
        if (cancelled) return;
        setLocalities(locs.length ? locs : FEATURED_LOCALITIES);
        setCuisines(cuisineList.length ? cuisineList : FEATURED_CUISINES);
        setMetaError(null);
      } catch {
        if (!cancelled) {
          setMetaError(
            "Could not reach the API for live localities/cuisines. Using curated defaults — start FastAPI on :8000 for full data.",
          );
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const sortedLocalities = useMemo(() => {
    const names = [...localities];
    for (const selected of prefs.localities) {
      if (!names.some((name) => name.toLowerCase() === selected.toLowerCase())) {
        names.push(selected);
      }
    }
    return names.sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base" }));
  }, [localities, prefs.localities]);

  const filteredLocalityOptions = useMemo(() => {
    const q = localityQuery.trim().toLowerCase();
    if (!q) return sortedLocalities;
    return sortedLocalities.filter((name) => name.toLowerCase().includes(q));
  }, [localityQuery, sortedLocalities]);

  const cuisineChips = useMemo(() => {
    const featured = FEATURED_CUISINES.filter((name) =>
      cuisines.some((c) => c.toLowerCase() === name.toLowerCase()),
    );
    const extras = ["Continental", "Cafe", "Chinese", "Biryani"].filter((name) =>
      cuisines.some((c) => c.toLowerCase() === name.toLowerCase()),
    );
    const merged = Array.from(new Set([...featured, ...extras, ...cuisines]));
    return merged.slice(0, 18);
  }, [cuisines]);

  const modeLabel =
    prefs.diningMode === "both"
      ? "Dine-in & Delivery"
      : prefs.diningMode === "dine-in"
        ? "Dine-in"
        : "Delivery";

  function update(partial: Partial<PreferenceState>) {
    setActiveOccasion(null);
    setPrefs((prev) => {
      const next = { ...prev, ...partial };
      savePreferences(next);
      return next;
    });
  }

  function toggleCuisine(name: string) {
    const exists = prefs.cuisines.includes(name);
    update({
      cuisines: exists
        ? prefs.cuisines.filter((c) => c !== name)
        : [...prefs.cuisines, name],
    });
  }

  function toggleLocality(name: string) {
    const exists = prefs.localities.some(
      (item) => item.toLowerCase() === name.toLowerCase(),
    );
    update({
      localities: exists
        ? prefs.localities.filter((item) => item.toLowerCase() !== name.toLowerCase())
        : [...prefs.localities, name],
    });
  }

  function onPickOccasion(id: string) {
    const preset = OCCASION_PRESETS.find((item) => item.id === id);
    if (!preset) return;
    setPrefs((prev) => {
      const next = applyOccasion(prev, preset);
      savePreferences(next);
      return next;
    });
    setActiveOccasion(id);
  }

  function onShowRestaurants() {
    savePreferences(prefs);
    router.push(resultsHref(prefs));
  }

  if (!hydrated) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-light-surface">
        <p className="font-body text-body-md text-light-on-surface-variant">
          Loading preferences…
        </p>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader stepLabel="Step 1 of 2 · Preferences" />

      <main className="mx-auto grid w-full max-w-[1200px] flex-1 grid-cols-1 items-start gap-gutter-xl px-gutter-lg py-gutter-xl lg:grid-cols-12">
        <div className="flex flex-col gap-gutter-lg lg:col-span-8">
          <section className="flex flex-col gap-gutter-xs">
            <h1 className="text-balance font-headline text-display-lg text-light-on-surface">
              Find restaurants that fit your taste and budget
            </h1>
            <p className="max-w-prose text-pretty font-body text-body-lg text-light-on-surface-variant">
              Pick your dining mode, neighborhood, and spend for two so we only
              show places you will actually want to visit or order from.
            </p>
            {metaError ? (
              <p className="rounded-md border border-warning/30 bg-light-surface-container-low px-3 py-2 font-body text-body-md text-warning">
                {metaError}
              </p>
            ) : null}
          </section>

          <section className="flex flex-col gap-gutter-lg rounded-lg border border-light-outline-variant bg-light-surface-container-lowest p-gutter-lg">
            <div className="flex flex-col gap-gutter-sm">
              <div className="flex items-baseline justify-between gap-gutter-sm">
                <h2 className="font-headline text-title-lg text-light-on-surface">
                  Start from an occasion
                </h2>
                <span className="font-body text-label-sm text-light-on-surface-variant">
                  Optional shortcut
                </span>
              </div>
              <div className="grid grid-cols-1 gap-gutter-sm sm:grid-cols-2 lg:grid-cols-3">
                {OCCASION_PRESETS.map((preset) => {
                  const selected = activeOccasion === preset.id;
                  return (
                    <button
                      key={preset.id}
                      type="button"
                      onClick={() => onPickOccasion(preset.id)}
                      className={`flex items-start gap-gutter-sm rounded-md p-gutter-md text-left transition-colors duration-state-change ${
                        selected
                          ? "border-2 border-light-primary bg-light-surface-container-low text-light-primary"
                          : "border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface hover:border-light-primary"
                      }`}
                    >
                      <Icon
                        name={preset.icon}
                        className={`mt-0.5 text-[22px] ${selected ? "" : "text-light-on-surface-variant"}`}
                      />
                      <span>
                        <span className="block font-body text-title-md">
                          {preset.title}
                        </span>
                        <span className="block font-body text-label-sm text-light-on-surface-variant">
                          {preset.subtitle}
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
              <h2 className="font-headline text-title-lg text-light-on-surface">
                1. Dining mode
              </h2>
              <div
                className="grid grid-cols-1 gap-gutter-md sm:grid-cols-3"
                role="radiogroup"
                aria-label="Dining mode"
              >
                {MODE_OPTIONS.map((mode) => {
                  const selected = prefs.diningMode === mode.id;
                  return (
                    <button
                      key={mode.id}
                      type="button"
                      onClick={() => update({ diningMode: mode.id })}
                      className={`flex items-center gap-gutter-sm rounded-md p-gutter-md text-left transition-colors duration-state-change ${
                        selected
                          ? "border-2 border-light-primary bg-light-surface-container-low text-light-primary"
                          : "border border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface hover:border-light-primary"
                      }`}
                    >
                      <Icon
                        name={mode.icon}
                        className={`text-[22px] ${selected ? "" : "text-light-on-surface-variant"}`}
                      />
                      <div>
                        <span className="block font-body text-title-md">
                          {mode.title}
                        </span>
                        <span className="block font-body text-label-sm text-light-on-surface-variant">
                          {mode.subtitle}
                        </span>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
              <div className="flex items-baseline justify-between gap-gutter-sm">
                <h2 className="font-headline text-title-lg text-light-on-surface">
                  2. Localities
                </h2>
                <span className="font-body text-label-sm text-light-on-surface-variant">
                  {prefs.localities.length
                    ? `${prefs.localities.length} selected`
                    : sortedLocalities.length
                      ? `${sortedLocalities.length} areas · pick any`
                      : "Loading areas…"}
                </span>
              </div>
              <p className="font-body text-body-md text-light-on-surface-variant">
                Select one or more neighborhoods. Leave empty for anywhere in
                Bangalore.
              </p>
              <div className="flex flex-wrap gap-gutter-sm">
                <Chip
                  label="Anywhere in Bangalore"
                  selected={prefs.localities.length === 0}
                  onClick={() => update({ localities: [] })}
                />
                {prefs.localities.map((name) => (
                  <Chip
                    key={name}
                    label={name === "HSR" ? "HSR Layout" : name}
                    selected
                    onClick={() => toggleLocality(name)}
                  />
                ))}
              </div>
              <div className="relative flex items-center">
                <Icon
                  name="search"
                  className="pointer-events-none absolute left-3.5 text-[20px] text-light-primary"
                />
                <input
                  type="search"
                  value={localityQuery}
                  onChange={(e) => setLocalityQuery(e.target.value)}
                  placeholder="Search localities…"
                  className="w-full rounded-md border border-light-outline-variant bg-light-surface-container-lowest py-3 pl-11 pr-gutter-md font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
                />
              </div>
              <div
                className="max-h-56 overflow-y-auto rounded-md border border-light-outline-variant bg-light-surface-container-lowest"
                role="group"
                aria-label="Bangalore localities"
              >
                {filteredLocalityOptions.length ? (
                  filteredLocalityOptions.map((name) => {
                    const selected = prefs.localities.some(
                      (item) => item.toLowerCase() === name.toLowerCase(),
                    );
                    return (
                      <label
                        key={name}
                        className={`flex cursor-pointer items-center gap-gutter-sm border-b border-light-outline-variant px-gutter-md py-2.5 last:border-b-0 ${
                          selected
                            ? "bg-light-surface-container-low"
                            : "hover:bg-light-surface-container"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={selected}
                          onChange={() => toggleLocality(name)}
                          className="h-4 w-4 rounded border-light-outline text-light-primary focus:ring-light-primary"
                        />
                        <span className="font-body text-body-md text-light-on-surface">
                          {name === "HSR" ? "HSR Layout" : name}
                        </span>
                      </label>
                    );
                  })
                ) : (
                  <p className="px-gutter-md py-3 font-body text-body-md text-light-on-surface-variant">
                    No localities match “{localityQuery}”.
                  </p>
                )}
              </div>
            </div>

            <div className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
              <div className="flex items-baseline justify-between gap-gutter-sm">
                <h2 className="font-headline text-title-lg text-light-on-surface">
                  3. Budget for two
                </h2>
                <span className="font-mono text-mono-sm tabular-nums text-light-primary">
                  Selected: {prefs.budgetLabel}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-gutter-sm md:grid-cols-4">
                {BUDGET_BANDS.map((band) => {
                  const selected = prefs.budgetId === band.id;
                  return (
                    <button
                      key={band.id}
                      type="button"
                      onClick={() =>
                        update({
                          budgetId: band.id,
                          budgetMax: band.maxCost,
                          budgetLabel: band.label,
                        })
                      }
                      className={`flex flex-col gap-0.5 rounded-md p-3 text-left transition-colors duration-state-change ${
                        selected
                          ? "border-2 border-light-primary bg-light-surface-container-low"
                          : "border border-light-outline-variant bg-light-surface-container-lowest"
                      }`}
                    >
                      <span
                        className={`font-body text-label-lg tabular-nums ${selected ? "text-light-primary" : "text-light-on-surface"}`}
                      >
                        {band.label}
                      </span>
                      <span className="font-body text-label-sm text-light-on-surface-variant">
                        {band.hint}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
              <div className="flex items-baseline justify-between gap-gutter-sm">
                <h2 className="font-headline text-title-lg text-light-on-surface">
                  4. Minimum rating
                </h2>
                <span className="font-mono text-mono-sm tabular-nums text-light-primary">
                  {prefs.minRating <= 0
                    ? "Any rating"
                    : `≥ ${prefs.minRating.toFixed(1)} ★`}
                </span>
              </div>
              <label className="flex flex-col gap-gutter-sm">
                <input
                  type="range"
                  min={0}
                  max={5}
                  step={0.1}
                  value={prefs.minRating}
                  onChange={(e) =>
                    update({ minRating: Number.parseFloat(e.target.value) })
                  }
                  aria-label="Minimum rating"
                  className="rating-slider w-full"
                  style={
                    {
                      "--rating-pct": `${(prefs.minRating / 5) * 100}%`,
                    } as CSSProperties
                  }
                />
                <div className="flex justify-between font-body text-label-sm text-light-on-surface-variant">
                  <span>Any</span>
                  <span>2.5</span>
                  <span>5.0</span>
                </div>
              </label>
            </div>

            <div className="flex flex-col gap-gutter-sm border-t border-light-outline-variant pt-gutter-md">
              <h2 className="font-headline text-title-lg text-light-on-surface">
                5. Cuisines & preferences
              </h2>
              <p className="font-body text-body-md text-light-on-surface-variant">
                Optional — leave empty to explore any cuisine.
              </p>
              <div className="flex flex-wrap gap-gutter-sm">
                {cuisineChips.map((name) => (
                  <Chip
                    key={name}
                    label={name}
                    selected={prefs.cuisines.includes(name)}
                    onClick={() => toggleCuisine(name)}
                  />
                ))}
              </div>
              <label className="mt-2 flex flex-col gap-gutter-xs">
                <span className="font-body text-label-lg text-light-on-surface">
                  Anything else?
                </span>
                <input
                  type="text"
                  value={prefs.notes}
                  onChange={(e) => update({ notes: e.target.value })}
                  placeholder="e.g. family-friendly, outdoor seating"
                  className="w-full rounded-md border border-light-outline-variant bg-light-surface-container-lowest px-gutter-md py-3 font-body text-body-md text-light-on-surface placeholder:text-light-on-surface-variant focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
                />
              </label>
            </div>
          </section>
        </div>

        <aside className="sticky top-24 flex flex-col gap-gutter-md rounded-lg border border-light-outline-variant bg-light-surface-container-lowest p-gutter-lg lg:col-span-4">
          <header className="flex flex-col gap-1">
            <h2 className="font-headline text-headline-md text-light-on-surface">
              Your shortlist
            </h2>
            <p className="font-body text-body-md text-light-on-surface-variant">
              Updated live as you refine preferences.
            </p>
          </header>

          <dl className="flex flex-col gap-gutter-sm border-y border-light-outline-variant py-gutter-md">
            <div className="flex items-center justify-between gap-gutter-sm">
              <dt className="font-body text-body-md text-light-on-surface-variant">
                Mode
              </dt>
              <dd className="font-body text-label-lg text-light-on-surface">
                {modeLabel}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-gutter-sm">
              <dt className="font-body text-body-md text-light-on-surface-variant">
                Localities
              </dt>
              <dd className="max-w-[60%] text-right font-body text-label-lg text-light-on-surface">
                {prefs.localities.length
                  ? prefs.localities.length <= 2
                    ? prefs.localities.join(", ")
                    : `${prefs.localities.slice(0, 2).join(", ")} +${prefs.localities.length - 2}`
                  : "Anywhere in Bangalore"}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-gutter-sm">
              <dt className="font-body text-body-md text-light-on-surface-variant">
                Budget
              </dt>
              <dd className="font-body text-label-lg tabular-nums text-light-primary">
                {prefs.budgetLabel}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-gutter-sm">
              <dt className="font-body text-body-md text-light-on-surface-variant">
                Min rating
              </dt>
              <dd className="font-body text-label-lg tabular-nums text-light-on-surface">
                {prefs.minRating <= 0
                  ? "Any"
                  : `≥ ${prefs.minRating.toFixed(1)} ★`}
              </dd>
            </div>
            <div className="flex items-center justify-between gap-gutter-sm">
              <dt className="font-body text-body-md text-light-on-surface-variant">
                Cuisines
              </dt>
              <dd className="max-w-[60%] text-right font-body text-label-lg text-light-on-surface">
                {prefs.cuisines.length ? prefs.cuisines.join(", ") : "Any"}
              </dd>
            </div>
          </dl>

          <div className="flex items-center gap-gutter-sm text-light-tertiary">
            <Icon name="check_circle" className="text-[20px]" />
            <span className="font-body text-label-lg">
              Ready to show matching restaurants
            </span>
          </div>

          <button
            type="button"
            onClick={onShowRestaurants}
            className="inline-flex w-full items-center justify-center gap-gutter-sm rounded-md bg-light-primary px-gutter-lg py-3.5 font-body text-label-lg text-light-on-primary transition-colors duration-state-change hover:bg-light-primary-container"
          >
            Show restaurants
            <Icon name="arrow_forward" className="text-[18px]" />
          </button>
        </aside>
      </main>
    </div>
  );
}
