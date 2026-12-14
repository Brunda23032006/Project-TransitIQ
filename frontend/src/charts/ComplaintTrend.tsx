import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  asNumber,
  AXIS_PROPS,
  CURSOR_FILL,
  LEGEND_STYLE,
  NoData,
  payloadOf,
  TOOLTIP_STYLE,
} from "../components/chartTheme";
import {
  CHART_INK,
  formatAxisDate,
  formatCount,
  formatPercent,
  sequentialColor,
  SERIES_COLORS,
} from "../components/format";
import type { TimeSlotStat, TrendPoint } from "../types";

/** Complaints per period - its own chart, never a second axis on the rating trend. */
export function ComplaintTrendChart({
  points,
  period,
  height = 260,
}: {
  points: TrendPoint[];
  period: string;
  height?: number;
}) {
  if (points.length === 0) return <NoData label="complaints" />;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={points} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
        <CartesianGrid stroke={CHART_INK.grid} vertical={false} />
        <XAxis
          dataKey="period_start"
          tickFormatter={(value: string) => formatAxisDate(value, period)}
          minTickGap={28}
          {...AXIS_PROPS}
        />
        <YAxis allowDecimals={false} width={56} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          cursor={CURSOR_FILL}
          labelFormatter={(value) => formatAxisDate(String(value), period)}
          formatter={(value, name) => [formatCount(asNumber(value)), String(name)]}
        />
        <Legend wrapperStyle={LEGEND_STYLE} />
        <Bar
          isAnimationActive={false}
          dataKey="complaint_count"
          name="Complaints"
          fill={SERIES_COLORS[0]}
          radius={[4, 4, 0, 0]}
          maxBarSize={22}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Complaint density by time of day - sequential ramp, magnitude encoding. */
export function TimeSlotChart({
  slots,
  height = 280,
}: {
  slots: TimeSlotStat[];
  height?: number;
}) {
  if (slots.every((slot) => slot.feedback_count === 0)) return <NoData label="feedback" />;

  const maxRate = Math.max(...slots.map((slot) => slot.complaint_rate), 0.0001);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={slots} layout="vertical" margin={{ top: 4, right: 52, left: 8, bottom: 4 }}>
        <CartesianGrid stroke={CHART_INK.grid} horizontal={false} />
        <XAxis
          type="number"
          domain={[0, 1]}
          tickFormatter={(value: number) => formatPercent(value)}
          {...AXIS_PROPS}
        />
        <YAxis type="category" dataKey="label" width={92} {...AXIS_PROPS} />
        <Tooltip
          {...TOOLTIP_STYLE}
          cursor={CURSOR_FILL}
          formatter={(value, _n, item) => {
            const row = payloadOf<TimeSlotStat>(item);
            return [
              `${formatPercent(asNumber(value), 1)} of ${formatCount(row?.feedback_count)} entries`,
              "Complaint rate",
            ];
          }}
        />
        <Bar dataKey="complaint_rate" radius={[0, 4, 4, 0]} maxBarSize={20} isAnimationActive={false}>
          {slots.map((slot) => (
            <Cell key={slot.time_slot} fill={sequentialColor(slot.complaint_rate, maxRate)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
