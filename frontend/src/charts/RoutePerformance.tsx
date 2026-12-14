import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import {
  asNumber,
  AXIS_PROPS,
  CURSOR_FILL,
  NoData,
  payloadOf,
  TOOLTIP_STYLE,
} from "../components/chartTheme";
import { CHART_INK, sequentialColor, SERIES_COLORS } from "../components/format";
import type { RouteAnalyticsRow } from "../types";

/** One bar per route, coloured by health score. Click a bar to open the route. */
export function RoutePerformanceChart({
  routes,
  height = 300,
  onSelect,
}: {
  routes: RouteAnalyticsRow[];
  height?: number;
  onSelect?: (routeId: number) => void;
}) {
  const data = routes
    .filter((row) => row.health_score !== null)
    .map((row) => ({ ...row, label: `Route ${row.route_number}` }));

  if (data.length === 0) return <NoData label="scored routes" />;

  const maxScore = 100;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 16, left: -8, bottom: 0 }}>
        <CartesianGrid stroke={CHART_INK.grid} vertical={false} />
        <XAxis dataKey="label" {...AXIS_PROPS} interval={0} angle={-30} textAnchor="end" height={54} />
        <YAxis domain={[0, maxScore]} width={44} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          cursor={CURSOR_FILL}
          formatter={(value, _n, item) => {
            const row = payloadOf<RouteAnalyticsRow>(item);
            return [`${asNumber(value).toFixed(1)} / 100`, row?.route_name ?? "Health score"];
          }}
        />
        <Bar
          isAnimationActive={false}
          dataKey="health_score"
          name="Health score"
          radius={[4, 4, 0, 0]}
          maxBarSize={44}
          onClick={(entry) => {
            const routeId = (entry as { route_id?: number }).route_id;
            if (routeId !== undefined) onSelect?.(routeId);
          }}
          cursor={onSelect ? "pointer" : undefined}
        >
          {data.map((row) => (
            <Cell key={row.route_id} fill={sequentialColor(row.health_score ?? 0, maxScore)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

/** A single route's five rating averages on one 1-5 axis. */
export function RatingDimensionChart({
  values,
  height = 240,
}: {
  values: { label: string; value: number | null }[];
  height?: number;
}) {
  const data = values.filter((row) => row.value !== null);
  if (data.length === 0) return <NoData label="ratings" />;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 44, left: 8, bottom: 4 }}>
        <CartesianGrid stroke={CHART_INK.grid} horizontal={false} />
        <XAxis type="number" domain={[0, 5]} ticks={[0, 1, 2, 3, 4, 5]} {...AXIS_PROPS} />
        <YAxis type="category" dataKey="label" width={92} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          cursor={CURSOR_FILL}
          formatter={(value) => [`${asNumber(value).toFixed(2)} / 5`, "Average"]}
        />
        <Bar
          dataKey="value"
          radius={[0, 4, 4, 0]}
          maxBarSize={20}
          fill={SERIES_COLORS[0]}
          isAnimationActive={false}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}
