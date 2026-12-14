import { formatCount, formatPercent, formatRating, formatScore } from "./format";
import { HealthBadge, TrendBadge } from "./ui";
import type { RouteSummary } from "../types";

/**
 * The case study's example output for one route, computed live:
 * overall rating, top two issues, worst period, complaints this month.
 */
export default function RouteCard({ summary }: { summary: RouteSummary }) {
  const [topIssue, secondIssue] = summary.top_issues;

  return (
    <div className="card mb-6 p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-semibold">Route {summary.route_number}</h2>
            <HealthBadge score={summary.health.health_score} />
            <TrendBadge
              status={summary.comparison.status}
              change={summary.comparison.rating_change_pct}
            />
          </div>
          <p className="mt-1 text-sm text-slate-500">{summary.route_name}</p>
        </div>
        <div className="text-right">
          <p className="text-xs tracking-wide text-slate-500 uppercase">Health score</p>
          <p className="tabular text-3xl font-semibold">
            {formatScore(summary.health.health_score)}
            <span className="text-base font-normal text-slate-400">/100</span>
          </p>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div>
          <p className="text-xs text-slate-500">Overall rating</p>
          <p className="tabular text-lg font-semibold">
            {formatRating(summary.ratings.average_overall_rating)}
          </p>
        </div>
        <div>
          <p className="text-xs text-slate-500">Top issue</p>
          <p className="text-lg font-semibold">{topIssue?.label ?? "-"}</p>
          {topIssue && (
            <p className="text-xs text-slate-500">{formatPercent(topIssue.share)} of complaints</p>
          )}
        </div>
        <div>
          <p className="text-xs text-slate-500">Second issue</p>
          <p className="text-lg font-semibold">{secondIssue?.label ?? "-"}</p>
          {secondIssue && (
            <p className="text-xs text-slate-500">{formatPercent(secondIssue.share)} of complaints</p>
          )}
        </div>
        <div>
          <p className="text-xs text-slate-500">Worst period</p>
          <p className="text-lg font-semibold">{summary.worst_time_slot?.label ?? "-"}</p>
          {summary.worst_time_slot && (
            <p className="text-xs text-slate-500">
              {formatPercent(summary.worst_time_slot.complaint_rate)} complaint rate
            </p>
          )}
        </div>
        <div>
          <p className="text-xs text-slate-500">Complaints this month</p>
          <p className="tabular text-lg font-semibold">
            {formatCount(summary.complaints.complaints_this_month)}
          </p>
          <p className="text-xs text-slate-500">
            {formatCount(summary.complaints.total_complaints)} all time
          </p>
        </div>
      </div>
    </div>
  );
}
