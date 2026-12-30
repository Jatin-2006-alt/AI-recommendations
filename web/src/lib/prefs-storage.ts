import {
  BUDGET_BANDS,
  DEFAULT_PREFERENCES,
  type DiningMode,
  type PreferenceState,
} from "./types";

const KEY = "zesttable.preferences.v1";

export function loadPreferences(): PreferenceState {
  if (typeof window === "undefined") return DEFAULT_PREFERENCES;
  try {
    const raw = window.sessionStorage.getItem(KEY);
    if (!raw) return DEFAULT_PREFERENCES;
    return normalizePrefs({ ...DEFAULT_PREFERENCES, ...JSON.parse(raw) });
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function savePreferences(prefs: PreferenceState): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.setItem(KEY, JSON.stringify(normalizePrefs(prefs)));
}

export function prefsToSearchParams(prefs: PreferenceState): URLSearchParams {
  const params = new URLSearchParams();
  params.set("city", prefs.city || "Bangalore");
  if (prefs.localities.length) params.set("localities", prefs.localities.join(","));
  params.set("budget", String(prefs.budgetMax));
  params.set("budgetId", prefs.budgetId);
  if (prefs.cuisines.length) params.set("cuisines", prefs.cuisines.join(","));
  params.set("rating", String(prefs.minRating));
  params.set("mode", prefs.diningMode);
  if (prefs.notes.trim()) params.set("notes", prefs.notes.trim());
  return params;
}

export function prefsFromSearchParams(
  params: URLSearchParams,
): PreferenceState | null {
  if (![...params.keys()].some((k) => k !== "")) return null;
  const hasSignal =
    params.has("budget") ||
    params.has("cuisines") ||
    params.has("rating") ||
    params.has("localities") ||
    params.has("locality") ||
    params.has("notes") ||
    params.has("mode");
  if (!hasSignal) return null;

  const budgetMax = Number(params.get("budget") || DEFAULT_PREFERENCES.budgetMax);
  const budgetId =
    params.get("budgetId") ||
    BUDGET_BANDS.find((b) => b.maxCost === budgetMax)?.id ||
    DEFAULT_PREFERENCES.budgetId;
  const band =
    BUDGET_BANDS.find((b) => b.id === budgetId) ||
    BUDGET_BANDS.find((b) => b.maxCost === budgetMax) ||
    BUDGET_BANDS[1];

  const modeRaw = (params.get("mode") || DEFAULT_PREFERENCES.diningMode) as DiningMode;
  const diningMode: DiningMode = ["dine-in", "delivery", "both"].includes(modeRaw)
    ? modeRaw
    : "both";

  const localitiesFromList = (params.get("localities") || "")
    .split(",")
    .map((c) => c.trim())
    .filter(Boolean);
  const legacyLocality = params.get("locality")?.trim();
  const localities = localitiesFromList.length
    ? localitiesFromList
    : legacyLocality
      ? [legacyLocality]
      : [];

  return normalizePrefs({
    city: params.get("city") || "Bangalore",
    diningMode,
    localities,
    budgetId: band.id,
    budgetMax: Number.isFinite(budgetMax) ? budgetMax : band.maxCost,
    budgetLabel: band.label,
    cuisines: (params.get("cuisines") || "")
      .split(",")
      .map((c) => c.trim())
      .filter(Boolean),
    minRating: Number(params.get("rating") || DEFAULT_PREFERENCES.minRating),
    notes: params.get("notes") || "",
  });
}

export function resultsHref(prefs: PreferenceState): string {
  const qs = prefsToSearchParams(prefs).toString();
  return qs ? `/results?${qs}` : "/results";
}

function normalizePrefs(prefs: PreferenceState & { locality?: string | null }): PreferenceState {
  const band =
    BUDGET_BANDS.find((b) => b.id === prefs.budgetId) ||
    BUDGET_BANDS.find((b) => b.maxCost === prefs.budgetMax) ||
    BUDGET_BANDS[1];

  const fromList = Array.isArray(prefs.localities) ? prefs.localities : [];
  const legacy =
    typeof prefs.locality === "string" && prefs.locality.trim()
      ? [prefs.locality.trim()]
      : [];
  const localities = Array.from(
    new Set(
      [...fromList, ...legacy]
        .map((name) => name.trim())
        .filter(Boolean),
    ),
  );

  return {
    ...DEFAULT_PREFERENCES,
    ...prefs,
    city: prefs.city || "Bangalore",
    localities,
    budgetId: band.id,
    budgetMax: prefs.budgetMax || band.maxCost,
    budgetLabel: prefs.budgetLabel || band.label,
    cuisines: Array.isArray(prefs.cuisines) ? prefs.cuisines : [],
    minRating: Number.isFinite(prefs.minRating) ? prefs.minRating : 4.0,
    notes: prefs.notes || "",
  };
}
