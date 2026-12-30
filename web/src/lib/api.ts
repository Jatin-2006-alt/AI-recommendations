import type {
  PreferenceState,
  RecommendationResponse,
  UserPreferencesPayload,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") ||
  "http://127.0.0.1:8000";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`API ${path} failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export async function fetchLocalities(city = "Bangalore"): Promise<string[]> {
  const data = await getJson<{ localities: string[] }>(
    `/api/v1/meta/localities?city=${encodeURIComponent(city)}`,
  );
  return data.localities;
}

export async function fetchCuisines(city = "Bangalore"): Promise<string[]> {
  const data = await getJson<{ cuisines: string[] }>(
    `/api/v1/meta/cuisines?city=${encodeURIComponent(city)}`,
  );
  return data.cuisines;
}

export function prefsToPayload(
  prefs: PreferenceState,
  topN = 12,
): UserPreferencesPayload {
  const modeNote =
    prefs.diningMode === "both"
      ? "dine-in and delivery"
      : prefs.diningMode === "dine-in"
        ? "dine-in preferred"
        : "delivery preferred";
  const notes = [prefs.notes.trim(), modeNote].filter(Boolean).join("; ");

  return {
    city: prefs.city,
    localities: prefs.localities,
    locality: prefs.localities.length === 1 ? prefs.localities[0] : null,
    budget: prefs.budgetMax,
    cuisines: prefs.cuisines,
    cuisine_match: "any",
    min_rating: prefs.minRating,
    additional_notes: notes,
    top_n: topN,
  };
}

export async function recommend(
  prefs: PreferenceState,
  topN = 12,
): Promise<RecommendationResponse> {
  const response = await fetch(`${API_BASE}/api/v1/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(prefsToPayload(prefs, topN)),
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Recommend failed (${response.status}): ${detail}`);
  }
  return response.json() as Promise<RecommendationResponse>;
}

export { API_BASE };
