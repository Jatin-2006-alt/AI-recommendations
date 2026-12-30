import { BUDGET_BANDS, type PreferenceState } from "./types";

export function relaxMinRating(prefs: PreferenceState): PreferenceState {
  if (prefs.minRating <= 0) return prefs;
  const next = Math.max(3.0, Math.round((prefs.minRating - 0.5) * 10) / 10);
  return { ...prefs, minRating: next };
}

export function widenBudget(prefs: PreferenceState): PreferenceState {
  const widenedMax = Math.max(
    prefs.budgetMax + 150,
    Math.ceil(prefs.budgetMax * 1.25),
  );
  const band =
    BUDGET_BANDS.find((b) => b.maxCost >= widenedMax) ||
    BUDGET_BANDS[BUDGET_BANDS.length - 1];
  return {
    ...prefs,
    budgetId: band.id,
    budgetMax: widenedMax,
    budgetLabel:
      band.id === "2500-plus"
        ? `Up to ₹${widenedMax.toLocaleString("en-IN")}`
        : band.label,
  };
}

export function clearLocality(prefs: PreferenceState): PreferenceState {
  return { ...prefs, localities: [] };
}
