export type DiningMode = "dine-in" | "delivery" | "both";

export type BudgetBand = {
  id: string;
  label: string;
  hint: string;
  maxCost: number;
};

export type UserPreferencesPayload = {
  city: string;
  localities: string[];
  locality: string | null;
  budget: number;
  cuisines: string[];
  cuisine_match: "any" | "all";
  min_rating: number;
  additional_notes: string;
  top_n: number;
};

export type RankedRecommendation = {
  rank: number;
  restaurant_id: number;
  name: string;
  cuisines_display: string;
  rating: number | null;
  estimated_cost_for_two: number | null;
  cost_band: "low" | "medium" | "high" | null;
  neighborhood: string | null;
  explanation: string;
  url: string | null;
  dish_liked?: string | null;
  match_reasons?: string[];
};

export type RecommendationResponse = {
  request_id: string;
  mode: "gemini" | "filter_only";
  summary: string;
  items: RankedRecommendation[];
  warnings: string[];
  filters_applied: Record<string, unknown>;
  empty: boolean;
  empty_message: string | null;
  cache_hit: boolean;
  latency_ms: number;
  model: string | null;
  shortlist_size: number;
};

export type PreferenceState = {
  city: string;
  diningMode: DiningMode;
  localities: string[];
  budgetId: string;
  budgetMax: number;
  budgetLabel: string;
  cuisines: string[];
  minRating: number;
  notes: string;
};

export const BUDGET_BANDS: BudgetBand[] = [
  { id: "under-500", label: "Under ₹500", hint: "Quick & casual", maxCost: 500 },
  {
    id: "500-1200",
    label: "₹500 – ₹1,200",
    hint: "Everyday dining",
    maxCost: 1200,
  },
  {
    id: "1200-2500",
    label: "₹1,200 – ₹2,500",
    hint: "Date & groups",
    maxCost: 2500,
  },
  { id: "2500-plus", label: "₹2,500+", hint: "Fine dining", maxCost: 5000 },
];

export const DEFAULT_PREFERENCES: PreferenceState = {
  city: "Bangalore",
  diningMode: "both",
  localities: [],
  budgetId: "500-1200",
  budgetMax: 1200,
  budgetLabel: "₹500 – ₹1,200",
  cuisines: [],
  minRating: 4.0,
  notes: "",
};

export const FEATURED_LOCALITIES = [
  "Indiranagar",
  "Koramangala 5th Block",
  "HSR",
  "Whitefield",
  "Jayanagar",
  "Bellandur",
  "MG Road",
  "BTM",
];

export const FEATURED_CUISINES = [
  "North Indian",
  "Italian",
  "Chinese",
  "South Indian",
  "Continental",
  "Cafe",
];
