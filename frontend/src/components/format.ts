import type { SeverityKey, TrendStatus } from "../types";

/** One place for every number-to-string rule, so the UI is consistent. */

export function formatRating(value: number | null | undefined, suffix = "/5"): string {
  if (value === null || value === undefined) return "-";
  return `${value.toFixed(2)}${suffix}`;
}

export function formatPercent(share: number | null | undefined, digits = 0): string {
  if (share === null || share === undefined) return "-";
  return `${(share * 100).toFixed(digits)}%`;
}

/** For values that are already a percentage, e.g. rating_change_pct. */
export function formatChange(pct: number | null | undefined, digits = 1): string {
  if (pct === null || pct === undefined) return "-";
  const sign = pct > 0 ? "+" : "";
  return `${sign}${pct.toFixed(digits)}%`;
}

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return "-";
  return value.toLocaleString();
}

export function formatScore(value: number | null | undefined): string {
  if (value === null || value === undefined) return "-";
  return value.toFixed(1);
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleDateString(undefined, {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString(undefined, {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Shortens a daily/weekly/monthly bucket label for chart axes. */
export function formatAxisDate(iso: string, period: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  if (period === "monthly") {
    return date.toLocaleDateString(undefined, { month: "short", year: "2-digit" });
  }
  return date.toLocaleDateString(undefined, { day: "2-digit", month: "short" });
}

/**
 * Severity uses the reserved status palette, never the categorical series
 * slots, so a severity colour can never be mistaken for a data series. `color`
 * is the chart mark; `bg`/`text` are the badge, which always carries the word
 * as well - status is never communicated by colour alone.
 */
export const SEVERITY_STYLES: Record<SeverityKey, { bg: string; text: string; color: string }> = {
  low: { bg: "#e6f6e6", text: "#0b5c0b", color: "#0ca30c" },
  medium: { bg: "#fdf3d9", text: "#7a5200", color: "#fab219" },
  high: { bg: "#fbeade", text: "#8a3b17", color: "#ec835a" },
  critical: { bg: "#fae4e4", text: "#8f2020", color: "#d03b3b" },
};

/** Ordered worst-last, which is how severity is stacked and legended. */
export const SEVERITY_ORDER: SeverityKey[] = ["low", "medium", "high", "critical"];

export const TREND_STYLES: Record<TrendStatus, { label: string; bg: string; text: string }> = {
  improving: { label: "Improving", bg: "#e6f6e6", text: "#0b5c0b" },
  stable: { label: "Stable", bg: "#ecebe6", text: "#52514e" },
  deteriorating: { label: "Deteriorating", bg: "#fae4e4", text: "#8f2020" },
  insufficient_data: { label: "Not enough data", bg: "#f0efec", text: "#898781" },
};

/**
 * Categorical palette. Slots are assigned in this fixed order and never cycled,
 * because the ordering is what keeps adjacent pairs distinguishable under
 * colour-vision deficiency. Do not reorder without re-validating.
 */
export const SERIES_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"];

/** Single-hue ramp for magnitude (complaint density). Light = low, dark = high. */
export const SEQUENTIAL_RAMP = ["#cde2fb", "#86b6ef", "#5598e7", "#2a78d6", "#1c5cab", "#104281"];

export function sequentialColor(value: number, max: number): string {
  if (max <= 0) return SEQUENTIAL_RAMP[0];
  const index = Math.min(
    SEQUENTIAL_RAMP.length - 1,
    Math.floor((value / max) * SEQUENTIAL_RAMP.length),
  );
  return SEQUENTIAL_RAMP[Math.max(0, index)];
}

/** Fixed colour per category, so a filter can never repaint the survivors. */
export const CATEGORY_COLORS: Record<string, string> = {
  crowding: SERIES_COLORS[0],
  punctuality: SERIES_COLORS[1],
  cleanliness: SERIES_COLORS[2],
  service_driver: SERIES_COLORS[3],
  route_stop: SERIES_COLORS[4],
  other: SERIES_COLORS[5],
};

export const CHART_INK = {
  grid: "#e1e0d9",
  axis: "#c3c2b7",
  muted: "#898781",
  secondary: "#52514e",
  surface: "#fcfcfb",
};

/**
 * Health score bands. Deliberately coarse: the score is an index built from
 * weighted components, so presenting it to the decimal point as a precise
 * grade would overstate what it can tell you.
 */
export function healthBand(score: number | null): { label: string; bg: string; text: string } {
  if (score === null) return { label: "Unmeasured", bg: "#f0efec", text: "#898781" };
  if (score >= 75) return { label: "Healthy", bg: "#e6f6e6", text: "#0b5c0b" };
  if (score >= 55) return { label: "Watch", bg: "#fdf3d9", text: "#7a5200" };
  if (score >= 40) return { label: "At risk", bg: "#fbeade", text: "#8a3b17" };
  return { label: "Critical", bg: "#fae4e4", text: "#8f2020" };
}

export const RATING_DIMENSIONS = [
  { key: "average_overall_rating", label: "Overall" },
  { key: "average_punctuality_rating", label: "Punctuality" },
  { key: "average_cleanliness_rating", label: "Cleanliness" },
  { key: "average_crowding_rating", label: "Crowding" },
  { key: "average_driver_behavior_rating", label: "Driver" },
] as const;
