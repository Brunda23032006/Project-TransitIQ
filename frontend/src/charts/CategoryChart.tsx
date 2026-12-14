import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import {
  asNumber,
  LEGEND_STYLE,
  NoData,
  payloadOf,
  TOOLTIP_STYLE,
} from "../components/chartTheme";
import { CATEGORY_COLORS, CHART_INK, formatCount, formatPercent } from "../components/format";
import type { CategoryCount } from "../types";

/** Complaint share per category - categorical colour, fixed per category. */
export function CategoryDonut({
  categories,
  height = 260,
}: {
  categories: CategoryCount[];
  height?: number;
}) {
  const data = categories.filter((row) => row.count > 0);
  if (data.length === 0) return <NoData label="complaints" />;

  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie
          isAnimationActive={false}
          data={data}
          dataKey="count"
          nameKey="label"
          innerRadius="52%"
          outerRadius="80%"
          paddingAngle={2}
          stroke={CHART_INK.surface}
          strokeWidth={2}
        >
          {data.map((row) => (
            <Cell key={row.category} fill={CATEGORY_COLORS[row.category]} />
          ))}
        </Pie>
        <Tooltip
          {...TOOLTIP_STYLE}
          formatter={(value, _name, item) => {
            const row = payloadOf<CategoryCount>(item);
            return [
              `${formatCount(asNumber(value))} (${formatPercent(row?.share ?? 0)})`,
              row?.label ?? "",
            ];
          }}
        />
        <Legend wrapperStyle={LEGEND_STYLE} iconType="circle" />
      </PieChart>
    </ResponsiveContainer>
  );
}

/** Table view of the same numbers, so nothing depends on reading colour alone. */
export function CategoryTable({ categories }: { categories: CategoryCount[] }) {
  const data = categories.filter((row) => row.count > 0);
  if (data.length === 0) return null;

  return (
    <table className="mt-4 w-full text-sm">
      <thead>
        <tr className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
          <th className="py-2 font-semibold">Category</th>
          <th className="py-2 text-right font-semibold">Complaints</th>
          <th className="py-2 text-right font-semibold">Share</th>
        </tr>
      </thead>
      <tbody>
        {data.map((row) => (
          <tr key={row.category} className="border-b border-slate-100 last:border-0">
            <td className="py-2">
              <span className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ background: CATEGORY_COLORS[row.category] }}
                />
                {row.label}
              </span>
            </td>
            <td className="tabular py-2 text-right">{formatCount(row.count)}</td>
            <td className="tabular py-2 text-right text-slate-600">{formatPercent(row.share)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Donut plus table, the way every page shows the category split. */
export function CategoryChart({
  categories,
  height,
}: {
  categories: CategoryCount[];
  height?: number;
}) {
  return (
    <>
      <CategoryDonut categories={categories} height={height} />
      <CategoryTable categories={categories} />
    </>
  );
}
