import { BUDGET_BANDS, type PreferenceState } from "./types";

export type OccasionPreset = {
  id: string;
  title: string;
  subtitle: string;
  icon: string;
  patch: Partial<PreferenceState>;
};

function band(id: string) {
  const found = BUDGET_BANDS.find((b) => b.id === id);
  if (!found) {
    return {
      budgetId: "500-1200",
      budgetMax: 1200,
      budgetLabel: "₹500 – ₹1,200",
    };
  }
  return {
    budgetId: found.id,
    budgetMax: found.maxCost,
    budgetLabel: found.label,
  };
}

export const OCCASION_PRESETS: OccasionPreset[] = [
  {
    id: "date-night",
    title: "Date night",
    subtitle: "Romantic, quieter picks",
    icon: "favorite",
    patch: {
      diningMode: "dine-in",
      ...band("1200-2500"),
      cuisines: ["Italian", "Continental"],
      minRating: 4.2,
      notes: "romantic, quiet, outdoor seating",
    },
  },
  {
    id: "family",
    title: "Family meal",
    subtitle: "Casual, kid-friendly",
    icon: "groups",
    patch: {
      diningMode: "dine-in",
      ...band("500-1200"),
      cuisines: ["North Indian", "South Indian"],
      minRating: 4.0,
      notes: "family-friendly, casual dining",
    },
  },
  {
    id: "quick-solo",
    title: "Quick solo",
    subtitle: "Fast bites nearby",
    icon: "bolt",
    patch: {
      diningMode: "both",
      ...band("under-500"),
      cuisines: ["Cafe", "South Indian"],
      minRating: 3.8,
      notes: "quick service, quick bites",
    },
  },
  {
    id: "team-lunch",
    title: "Team lunch",
    subtitle: "Group-friendly mid budget",
    icon: "work",
    patch: {
      diningMode: "dine-in",
      ...band("500-1200"),
      cuisines: ["North Indian", "Chinese"],
      minRating: 4.0,
      notes: "team lunch, group-friendly",
    },
  },
  {
    id: "celebration",
    title: "Celebration",
    subtitle: "Special night out",
    icon: "celebration",
    patch: {
      diningMode: "dine-in",
      ...band("2500-plus"),
      cuisines: ["North Indian", "Continental"],
      minRating: 4.3,
      notes: "celebration, fine dining, drinks",
    },
  },
];

export function applyOccasion(
  current: PreferenceState,
  preset: OccasionPreset,
): PreferenceState {
  return {
    ...current,
    ...preset.patch,
    city: current.city || "Bangalore",
    localities: current.localities,
  };
}
