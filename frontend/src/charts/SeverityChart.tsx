import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import {
  asNumber,
  AXIS_PROPS,
  CURSOR_FILL,
  NoData,
  payloadOf,
  TOOLTIP_STYLE,
} from "../components/chartTheme";
import {
  CHART_INK,
  formatCount,
  formatPercent,
  SEVERITY_ORDER,
  SEVERITY_STYLES,
} from "../components/format";
import type { SeverityCount } from "../types";

/** Severity distribution - reserved status palette, ordered low to critical. */
export function SeverityChart({
  severities,
  height = 260,
}: {
  severities: SeverityCount[];
  height?: number;
}) {
  const byKey = new Map(severities.map((row) => [row.severity, row]));
  const data = SEVERITY_ORDER.map((key) => byKey.get(key)).filter(
    (row): row is SeverityCount => row !== undefined,
  );

  if (data.every((row) => row.count === 0)) return <NoData label="feedback" />;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 16, left: -8, bottom: 0 }}>
        <CartesianGrid stroke={CHART_INK.grid} vertical={false} />
        <XAxis dataKey="label" {...AXIS_PROPS} />
        <YAxis allowDecimals={false} width={56} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          cursor={CURSOR_FILL}
          formatter={(value, _n, item) => {
            const row = payloadOf<SeverityCount>(item);
            return [
              `${formatCount(asNumber(value))} (${formatPercent(row?.share ?? 0)})`,
              "Feedback",
            ];
          }}
        />
        <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={56} isAnimationActive={false}>
          {data.map((row) => (
            <Cell key={row.severity} fill={SEVERITY_STYLES[row.severity].color} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
