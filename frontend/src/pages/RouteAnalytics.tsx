import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";

import { CategoryChart } from "../charts/CategoryChart";
import { ComplaintTrendChart, TimeSlotChart } from "../charts/ComplaintTrend";
import { RatingTrendChart } from "../charts/RatingTrend";
import { RatingDimensionChart } from "../charts/RoutePerformance";
import { SeverityChart } from "../charts/SeverityChart";
import {
  formatCount,
  formatPercent,
  formatRating,
  formatScore,
  RATING_DIMENSIONS,
} from "../components/format";
import RouteCard from "../components/RouteCard";
import StatCard from "../components/StatCard";
import {
  AsyncSection,
  Card,
  EmptyState,
  HealthBadge,
  InsightList,
  PageHeader,
  Pill,
  TableShell,
  Td,
  Th,
  TrendBadge,
} from "../components/ui";
import { api, useApi } from "../services/api";
import type { Methodology, RouteRanking, RouteSummary } from "../types";

const COMPONENT_LABELS: Record<string, string> = {
  rating: "Average rating",
  punctuality: "Punctuality rating",
  complaint_rate: "Complaint rate (inverted)",
  severity_rate: "Severe rate (inverted)",
  trend: "Trend vs previous period",
};

/** Shows the score arithmetic so the number is never asked to be trusted blindly. */
function ScoreBreakdown({ health }: { health: RouteSummary["health"] }) {
  const normalised = health.components.normalised;
  const contributions = health.components.weighted_contribution;

  if (!normalised || !contributions) {
    return <p className="text-sm text-slate-500">{health.reason ?? "No score available."}</p>;
  }

  return (
    <>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
            <th className="py-2 font-semibold">Component</th>
            <th className="py-2 text-right font-semibold">Weight</th>
            <th className="py-2 text-right font-semibold">Value</th>
            <th className="py-2 text-right font-semibold">Points</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(health.weights).map(([key, weight]) => (
            <tr key={key} className="border-b border-slate-100 last:border-0">
              <td className="py-2">{COMPONENT_LABELS[key] ?? key}</td>
              <td className="tabular py-2 text-right text-slate-600">{(weight * 100).toFixed(0)}%</td>
              <td className="tabular py-2 text-right text-slate-600">
                {(normalised[key] ?? 0).toFixed(2)}
              </td>
              <td className="tabular py-2 text-right font-semibold">
                {((contributions[key] ?? 0) * 100).toFixed(1)}
              </td>
            </tr>
          ))}
          <tr className="border-t-2 border-slate-300">
            <td className="py-2 font-semibold">Health score</td>
            <td />
            <td />
            <td className="tabular py-2 text-right font-semibold">{formatScore(health.health_score)}</td>
          </tr>
        </tbody>
      </table>
      {!health.confident && health.reason && (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">{health.reason}</p>
      )}
    </>
  );
}

const COMPARISON_ROWS = [
  { key: "overall_rating", label: "Average rating", digits: 2 },
  { key: "punctuality_rating", label: "Punctuality", digits: 2 },
  { key: "cleanliness_rating", label: "Cleanliness", digits: 2 },
  { key: "crowding_rating", label: "Crowding", digits: 2 },
  { key: "driver_behavior_rating", label: "Driver behaviour", digits: 2 },
  { key: "complaint_count", label: "Complaints", digits: 0 },
  { key: "severe_count", label: "Severe complaints", digits: 0 },
  { key: "feedback_count", label: "Feedback volume", digits: 0 },
];

function ComparisonTable({ comparison }: { comparison: RouteSummary["comparison"] }) {
  if (!comparison.has_enough_data) {
    return (
      <EmptyState
        title="Not enough data to compare"
        description={`Both periods need at least ${comparison.min_feedback_per_period} feedback entries before a trend is reported.`}
      />
    );
  }

  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="border-b border-slate-200 text-left text-xs text-slate-500 uppercase">
          <th className="py-2 font-semibold">Metric</th>
          <th className="py-2 text-right font-semibold">Previous {comparison.period_days}d</th>
          <th className="py-2 text-right font-semibold">Current {comparison.period_days}d</th>
          <th className="py-2 text-right font-semibold">Change</th>
        </tr>
      </thead>
      <tbody>
        {COMPARISON_ROWS.map((row) => {
          const previous = comparison.previous[row.key];
          const current = comparison.current[row.key];
          const change = comparison.changes[`${row.key}_change_pct`];
          // For ratings a rise is good; for complaint counts a rise is bad.
          const inverse = row.key.includes("count");
          const good = change === null || change === undefined ? null : inverse ? change < 0 : change > 0;
          const color = good === null || change === 0 ? "#52514e" : good ? "#0b5c0b" : "#8f2020";

          return (
            <tr key={row.key} className="border-b border-slate-100 last:border-0">
              <td className="py-2">{row.label}</td>
              <td className="tabular py-2 text-right text-slate-600">
                {previous === null || previous === undefined ? "-" : previous.toFixed(row.digits)}
              </td>
              <td className="tabular py-2 text-right font-medium">
                {current === null || current === undefined ? "-" : current.toFixed(row.digits)}
              </td>
              <td className="tabular py-2 text-right font-semibold" style={{ color }}>
                {change === null || change === undefined
                  ? "-"
                  : `${change > 0 ? "+" : ""}${change.toFixed(1)}%`}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function RankingTable({
  rows,
  selectedId,
  onSelect,
}: {
  rows: RouteRanking[];
  selectedId: number | null;
  onSelect: (routeId: number) => void;
}) {
  return (
    <TableShell
      head={
        <>
          <Th>#</Th>
          <Th>Route</Th>
          <Th align="right">Score</Th>
          <Th>Band</Th>
          <Th>Trend</Th>
          <Th align="right">Rating</Th>
          <Th align="right">Complaint rate</Th>
          <Th align="right">Severe rate</Th>
          <Th align="right">Feedback</Th>
        </>
      }
    >
      {rows.map((row) => {
        const raw = row.components.raw ?? {};
        const selected = row.route_id === selectedId;
        return (
          <tr
            key={row.route_id}
            className={`cursor-pointer border-b border-slate-100 last:border-0 hover:bg-slate-50 ${
              selected ? "bg-slate-50 font-medium" : ""
            }`}
            onClick={() => onSelect(row.route_id)}
          >
            <Td className="text-slate-500">{row.rank}</Td>
            <Td>
              <span className="font-semibold">Route {row.route_number}</span>
              <span className="block text-xs text-slate-500">{row.route_name}</span>
            </Td>
            <Td align="right" className="font-semibold">
              {formatScore(row.health_score)}
              {!row.confident && row.health_score !== null && (
                <span className="ml-1 text-xs text-amber-700" title={row.reason ?? "Low sample"}>
                  *
                </span>
              )}
            </Td>
            <Td>
              <HealthBadge score={row.health_score} />
            </Td>
            <Td>
              {row.trend_status ? (
                <TrendBadge status={row.trend_status} change={raw.rating_change_pct ?? null} />
              ) : (
                "-"
              )}
            </Td>
            <Td align="right">{formatRating(raw.average_overall_rating, "")}</Td>
            <Td align="right">{formatPercent(raw.complaint_rate)}</Td>
            <Td align="right">{formatPercent(raw.severe_rate)}</Td>
            <Td align="right">{formatCount(row.feedback_count)}</Td>
          </tr>
        );
      })}
    </TableShell>
  );
}

function MethodologyCard({ data }: { data: Methodology }) {
  return (
    <Card
      title="Methodology"
      subtitle="Read live from the API, so this always describes what the engine actually does."
    >
      <div className="grid gap-6 md:grid-cols-3">
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase">Health score weights</p>
          <ul className="mt-2 space-y-1 text-sm">
            {Object.entries(data.health_score_weights).map(([key, weight]) => (
              <li key={key} className="flex justify-between">
                <span className="text-slate-700">{key.replace("_", " ")}</span>
                <span className="tabular font-semibold">{(weight * 100).toFixed(0)}%</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase">Trend thresholds</p>
          <ul className="mt-2 space-y-1 text-sm text-slate-700">
            <li>
              Deteriorating at <strong>{data.deterioration_threshold_pct}%</strong> rating change or worse
            </li>
            <li>
              Improving at <strong>+{data.improvement_threshold_pct}%</strong> or better
            </li>
            <li>
              Needs <strong>{data.min_feedback_per_period}</strong> entries in each window
            </li>
            <li>
              Confident score from <strong>{data.min_feedback_for_confident_score}</strong> entries
            </li>
          </ul>
        </div>
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase">Severity rule</p>
          <ul className="mt-2 space-y-1 text-sm text-slate-700">
            {Object.entries(data.severity_rule).map(([key, value]) => (
              <li key={key}>
                <span className="font-medium">{key}</span>: {value}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Card>
  );
}

export default function RouteAnalytics() {
  const { routeId } = useParams();
  const navigate = useNavigate();
  const [period, setPeriod] = useState("weekly");
  const [comparisonDays, setComparisonDays] = useState(30);

  const routes = useApi(() => api.listRoutes({ limit: 200 }), []);
  const selectedId = routeId ? Number(routeId) : null;

  // Land on the first route when none is chosen, so the page is never blank.
  useEffect(() => {
    if (!selectedId && routes.data && routes.data.items.length > 0) {
      navigate(`/routes-analytics/${routes.data.items[0].id}`, { replace: true });
    }
  }, [selectedId, routes.data, navigate]);

  const summary = useApi(
    () => (selectedId ? api.routeSummary(selectedId, { days: comparisonDays }) : Promise.resolve(null)),
    [selectedId, comparisonDays],
  );
  const trends = useApi(
    () => (selectedId ? api.trends({ route_id: selectedId, period }) : Promise.resolve(null)),
    [selectedId, period],
  );
  const rankings = useApi(() => api.rankings({ days: comparisonDays }), [comparisonDays]);
  const methodology = useApi(() => api.methodology(), []);

  if (routes.data && routes.data.items.length === 0) {
    return (
      <>
        <PageHeader title="Route Analytics" />
        <EmptyState
          title="No routes yet"
          description="Seed the database or create a route before analysing one."
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Route Analytics"
        description="Per-route rating, issues, worst period and deterioration, and how every route ranks."
        action={
          <div className="flex flex-wrap gap-2">
            <select
              className="input w-auto min-w-56"
              value={selectedId ?? ""}
              onChange={(event) => navigate(`/routes-analytics/${event.target.value}`)}
              aria-label="Select route"
            >
              {routes.data?.items.map((route) => (
                <option key={route.id} value={route.id}>
                  Route {route.route_number} - {route.route_name}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-xs text-slate-600">
              Compare last
              <select
                className="input w-auto py-1 text-xs"
                value={comparisonDays}
                onChange={(event) => setComparisonDays(Number(event.target.value))}
              >
                <option value={14}>14 days</option>
                <option value={30}>30 days</option>
                <option value={60}>60 days</option>
                <option value={90}>90 days</option>
              </select>
            </label>
          </div>
        }
      />

      <AsyncSection state={summary} loadingHeight={140}>
        {(data) =>
          data === null ? (
            <EmptyState title="Select a route" />
          ) : (
            <>
              <RouteCard summary={data} />

              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <StatCard label="Feedback entries" value={formatCount(data.complaints.total_feedback)} />
                <StatCard
                  label="Complaint rate"
                  value={formatPercent(data.complaints.complaint_rate)}
                  hint="of all feedback"
                />
                <StatCard
                  label="Severe complaints"
                  value={formatCount(data.complaints.severe_complaints)}
                  hint={formatPercent(data.complaints.severe_rate)}
                />
                <StatCard
                  label="Rating change"
                  value={
                    data.comparison.rating_change_pct === null
                      ? "-"
                      : `${data.comparison.rating_change_pct > 0 ? "+" : ""}${data.comparison.rating_change_pct.toFixed(1)}%`
                  }
                  hint={`vs previous ${data.comparison.period_days} days`}
                />
              </div>

              <div className="mt-6">
                <Card title="Insights for this route">
                  <InsightList insights={data.insights} />
                </Card>
              </div>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Card
                  title="Rating trend"
                  action={
                    <select
                      className="input w-auto py-1 text-xs"
                      value={period}
                      onChange={(event) => setPeriod(event.target.value)}
                      aria-label="Trend period"
                    >
                      <option value="daily">Daily</option>
                      <option value="weekly">Weekly</option>
                      <option value="monthly">Monthly</option>
                    </select>
                  }
                >
                  <AsyncSection state={trends} isEmpty={(t) => !t || t.points.length === 0}>
                    {(t) => (t ? <RatingTrendChart points={t.points} period={t.period} /> : <span />)}
                  </AsyncSection>
                </Card>

                <Card title="Complaint volume">
                  <AsyncSection state={trends} isEmpty={(t) => !t || t.points.length === 0}>
                    {(t) => (t ? <ComplaintTrendChart points={t.points} period={t.period} /> : <span />)}
                  </AsyncSection>
                </Card>
              </div>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Card
                  title="Current period vs previous"
                  subtitle={`Two windows of ${data.comparison.period_days} days each.`}
                >
                  <ComparisonTable comparison={data.comparison} />
                </Card>

                <Card
                  title="How this health score was built"
                  subtitle="Each component is normalised to 0-1, multiplied by its weight, then scaled to 100."
                >
                  <ScoreBreakdown health={data.health} />
                </Card>
              </div>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Card title="Average rating by dimension">
                  <RatingDimensionChart
                    values={RATING_DIMENSIONS.map((dimension) => ({
                      label: dimension.label,
                      value: data.ratings[dimension.key],
                    }))}
                  />
                </Card>

                <Card title="Complaint density by time of day">
                  <TimeSlotChart slots={data.time_slots} />
                </Card>
              </div>

              <div className="mt-4 grid gap-4 xl:grid-cols-2">
                <Card title="Complaints by category">
                  <CategoryChart categories={data.categories} />
                </Card>

                <Card title="Severity distribution">
                  <SeverityChart severities={data.severities} />
                  <div className="mt-3 flex flex-wrap gap-2">
                    {data.severities.map((row) => (
                      <Pill key={row.severity}>
                        {row.label}: {formatCount(row.count)}
                      </Pill>
                    ))}
                  </div>
                </Card>
              </div>
            </>
          )
        }
      </AsyncSection>

      {/* How this route compares with the rest of the network */}
      <div className="mt-6">
        <Card
          title="Route Health Score ranking"
          subtitle="Best first. Click a row to open that route."
        >
          <AsyncSection state={rankings} isEmpty={(rows) => rows.length === 0}>
            {(rows) => (
              <RankingTable
                rows={rows}
                selectedId={selectedId}
                onSelect={(id) => navigate(`/routes-analytics/${id}`)}
              />
            )}
          </AsyncSection>
          <p className="mt-3 text-xs text-slate-500">
            * Fewer than the minimum feedback count for a confident score. The score is still shown,
            but treat it as indicative.
          </p>
        </Card>
      </div>

      <div className="mt-4">
        <AsyncSection state={methodology} loadingHeight={120}>
          {(data) => <MethodologyCard data={data} />}
        </AsyncSection>
      </div>
    </>
  );
}
