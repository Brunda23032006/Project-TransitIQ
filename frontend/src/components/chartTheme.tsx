import { CHART_INK } from "./format";
import { EmptyState } from "./ui";

// Shared Recharts configuration so every chart in src/charts/ reads as one
// system. Every chart uses ONE value axis: where two measures of different
// scale need showing (rating out of 5 and complaint volume) they are drawn as
// two separate charts rather than a dual-axis chart, which is unreadable.

/** Recharts hands tooltip values through as a loose union; narrow them here. */
export function asNumber(value: unknown): number {
  return typeof value === "number" ? value : Number(value ?? 0);
}

export function payloadOf<T>(item: unknown): T | undefined {
  return (item as { payload?: T } | undefined)?.payload;
}

export const AXIS_PROPS = {
  stroke: CHART_INK.axis,
  tick: { fill: CHART_INK.muted, fontSize: 11 },
  tickLine: false,
} as const;

export const TOOLTIP_STYLE = {
  contentStyle: {
    background: CHART_INK.surface,
    border: `1px solid ${CHART_INK.grid}`,
    borderRadius: 8,
    fontSize: 12,
    boxShadow: "0 4px 12px rgb(11 11 11 / 0.08)",
  },
  labelStyle: { color: CHART_INK.secondary, fontWeight: 600, marginBottom: 4 },
} as const;

export const LEGEND_STYLE = { fontSize: 12, color: CHART_INK.secondary } as const;

export const CURSOR_FILL = { fill: "rgb(11 11 11 / 0.04)" } as const;

export function NoData({ label }: { label: string }) {
  return (
    <EmptyState
      title="Nothing to chart yet"
      description={`No ${label} in the selected range. Submit feedback or widen the filters.`}
    />
  );
}
