import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { AXIS_PROPS, LEGEND_STYLE, NoData, TOOLTIP_STYLE } from "../components/chartTheme";
import { CHART_INK, formatAxisDate, SERIES_COLORS } from "../components/format";
import type { TrendPoint } from "../types";

/** Average overall rating per period on a single 1-5 axis, with a moving average. */
export function RatingTrendChart({
  points,
  period,
  height = 260,
}: {
  points: TrendPoint[];
  period: string;
  height?: number;
}) {
  const withData = points.filter((point) => point.average_overall_rating !== null);
  if (withData.length === 0) return <NoData label="ratings" />;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={points} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
        <CartesianGrid stroke={CHART_INK.grid} vertical={false} />
        <XAxis
          dataKey="period_start"
          tickFormatter={(value: string) => formatAxisDate(value, period)}
          minTickGap={28}
          {...AXIS_PROPS}
        />
        <YAxis domain={[1, 5]} ticks={[1, 2, 3, 4, 5]} width={44} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          labelFormatter={(value) => formatAxisDate(String(value), period)}
          formatter={(value, name) => [
            typeof value === "number" ? value.toFixed(2) : "no feedback",
            String(name),
          ]}
        />
        <Legend wrapperStyle={LEGEND_STYLE} iconType="plainline" />
        <Line
          isAnimationActive={false}
          type="monotone"
          dataKey="average_overall_rating"
          name="Period average"
          stroke={SERIES_COLORS[0]}
          strokeWidth={2}
          dot={false}
          activeDot={{ r: 4, strokeWidth: 2, stroke: CHART_INK.surface }}
          connectNulls={false}
        />
        <Line
          isAnimationActive={false}
          type="monotone"
          dataKey="rating_moving_average"
          name="Moving average"
          stroke={SERIES_COLORS[1]}
          strokeWidth={2}
          strokeDasharray="5 3"
          dot={false}
          connectNulls
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
