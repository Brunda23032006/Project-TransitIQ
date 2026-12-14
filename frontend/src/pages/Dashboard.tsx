import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { CategoryChart } from "../charts/CategoryChart";
import { ComplaintTrendChart, TimeSlotChart } from "../charts/ComplaintTrend";
import { RatingTrendChart } from "../charts/RatingTrend";
import { RoutePerformanceChart } from "../charts/RoutePerformance";
import { SeverityChart } from "../charts/SeverityChart";
import Filters, {
  countActive,
  EMPTY_FILTERS,
  toAnalyticsFilters,
  type FilterValues,
} from "../components/Filters";
import { formatCount, formatPercent, formatRating, formatScore } from "../components/format";
import StatCard from "../components/StatCard";
import {
  AsyncSection,
  Card,
  EmptyState,
  HealthBadge,
  InsightList,
  PageHeader,
  TableShell,
  Td,
  Th,
  TrendBadge,
} from "../components/ui";
import { api, useApi } from "../services/api";

const TREND_PERIODS = [
  { value: "daily", label: "Daily" },
  { value: "weekly", label: "Weekly" },
  { value: "monthly", label: "Monthly" },
];

// The low band is excluded here: filtering the dashboard to "not complaints"
// only makes every complaint chart empty.
const COMPLAINT_SEVERITIES = [
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export default function Dashboard() {
  const navigate = useNavigate();
  const [period, setPeriod] = useState("weekly");
  const [filterValues, setFilterValues] = useState<FilterValues>(EMPTY_FILTERS);

  const filters = toAnalyticsFilters(filterValues);
  const filterKey = JSON.stringify(filters);
  const filtered = countActive(filterValues) > 0;

  const routes = useApi(() => api.listRoutes({ limit: 200 }), []);
  const overview = useApi(() => api.overview(filters), [filterKey]);
  const trends = useApi(() => api.trends({ ...filters, period }), [filterKey, period]);
  const routeTable = useApi(() => api.routeTable(filters), [filterKey]);

  const worstSlot = useMemo(() => {
    if (!overview.data?.time_slots) return null;
    const eligible = overview.data.time_slots.filter((slot) => slot.feedback_count >= 5);
    if (eligible.length === 0) return null;
    return eligible.reduce((worst, slot) =>
      slot.complaint_rate > worst.complaint_rate ? slot : worst,
    );
  }, [overview.data]);

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Network-wide feedback and complaint analytics. Every figure is computed from the database on request; apply filters to narrow the view."
      />

      <Filters
        values={filterValues}
        onChange={setFilterValues}
        routes={routes.data?.items}
        idPrefix="dash"
        severityOptions={COMPLAINT_SEVERITIES}
      />

      {/* Headline numbers */}
      <AsyncSection state={overview} loadingHeight={100}>
        {(data) => (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <StatCard
              label={filtered ? "Feedback in range" : "Total feedback"}
              value={formatCount(data.complaints.total_feedback)}
              hint={filtered ? "matching filters" : "all time"}
            />
            <StatCard
              label="Average rating"
              value={formatRating(data.ratings.average_overall_rating)}
              hint="overall, 1-5"
            />
            <StatCard
              label="Complaints"
              value={formatCount(data.complaints.total_complaints)}
              hint={`${formatPercent(data.complaints.complaint_rate)} of feedback`}
            />
            <StatCard
              label="Severe complaints"
              value={formatCount(data.complaints.severe_complaints)}
              hint={`${formatPercent(data.complaints.severe_rate)} of feedback`}
            />
            <StatCard
              label="Deteriorating routes"
              value={formatCount(data.deteriorating_routes)}
              hint={`of ${data.active_routes} active, vs previous 30 days`}
            />
          </div>
        )}
      </AsyncSection>

      {/* Insights */}
      <div className="mt-6">
        <AsyncSection state={overview} loadingHeight={120}>
          {(data) => (
            <Card
              title="What the data says"
              subtitle="Generated from the current figures. A sentence only appears when its sample is large enough to support it."
            >
              <InsightList insights={data.insights} />
            </Card>
          )}
        </AsyncSection>
      </div>

      {/* Trends - two charts, never two axes on one chart */}
      <div className="mt-6 grid gap-4 xl:grid-cols-2">
        <Card
          title="Rating trend"
          subtitle="Average overall rating per period, with a moving average."
          action={
            <select
              className="input w-auto py-1 text-xs"
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
              aria-label="Trend period"
            >
              {TREND_PERIODS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          }
        >
          <AsyncSection
            state={trends}
            isEmpty={(data) => data.points.length === 0}
            emptyTitle="No trend data"
            emptyDescription="Seed the database or submit feedback to populate this chart."
          >
            {(data) => <RatingTrendChart points={data.points} period={data.period} />}
          </AsyncSection>
        </Card>

        <Card title="Complaint volume" subtitle="Complaints recorded per period.">
          <AsyncSection
            state={trends}
            isEmpty={(data) => data.points.length === 0}
            emptyTitle="No complaint data"
          >
            {(data) => <ComplaintTrendChart points={data.points} period={data.period} />}
          </AsyncSection>
        </Card>
      </div>

      {/* Distributions */}
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card title="Complaints by category" subtitle="Share of complaints across the six categories.">
          <AsyncSection state={overview}>
            {(data) => <CategoryChart categories={data.categories} />}
          </AsyncSection>
        </Card>

        <Card
          title="Severity distribution"
          subtitle="Low means the feedback is not a complaint. Severity grades how broad the dissatisfaction is."
        >
          <AsyncSection state={overview}>
            {(data) => <SeverityChart severities={data.severities} />}
          </AsyncSection>
        </Card>
      </div>

      {/* Time slots and route performance */}
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <Card
          title="Complaint density by time of day"
          subtitle={
            worstSlot
              ? `Worst period: ${worstSlot.label} at ${formatPercent(worstSlot.complaint_rate)} of feedback.`
              : "Share of feedback in each window that is a complaint."
          }
        >
          <AsyncSection state={overview}>
            {(data) => <TimeSlotChart slots={data.time_slots} />}
          </AsyncSection>
        </Card>

        <Card
          title="Route health scores"
          subtitle="0-100, weighted from rating, punctuality, complaint rate, severity and trend. Click a bar to open the route."
        >
          <AsyncSection state={routeTable} isEmpty={(rows) => rows.length === 0}>
            {(rows) => (
              <RoutePerformanceChart
                routes={rows}
                onSelect={(routeId) => navigate(`/routes-analytics/${routeId}`)}
              />
            )}
          </AsyncSection>
        </Card>
      </div>

      {/* Route table */}
      <div className="mt-4">
        <Card
          title="Routes needing attention"
          subtitle="Sorted by health score, worst first. Routes with too little feedback for a reliable score (*) are listed after the rest."
        >
          <AsyncSection state={routeTable} isEmpty={(rows) => rows.length === 0}>
            {(rows) =>
              rows.length === 0 ? (
                <EmptyState title="No routes yet" />
              ) : (
                <TableShell
                  head={
                    <>
                      <Th>Route</Th>
                      <Th align="right">Rating</Th>
                      <Th align="right">Feedback</Th>
                      <Th align="right">Complaints</Th>
                      <Th align="right">Health</Th>
                      <Th>Status</Th>
                      <Th>Trend</Th>
                      <Th>Top issue</Th>
                      <Th>Worst period</Th>
                    </>
                  }
                >
                  {rows.map((row) => (
                    <tr
                      key={row.route_id}
                      className="cursor-pointer border-b border-slate-100 last:border-0 hover:bg-slate-50"
                      onClick={() => navigate(`/routes-analytics/${row.route_id}`)}
                    >
                      <Td>
                        <span className="font-semibold">Route {row.route_number}</span>
                        <span className="block text-xs text-slate-500">{row.route_name}</span>
                      </Td>
                      <Td align="right">{formatRating(row.average_overall_rating, "")}</Td>
                      <Td align="right">{formatCount(row.feedback_count)}</Td>
                      <Td align="right">
                        {formatCount(row.complaint_count)}
                        <span className="block text-xs text-slate-500">
                          {formatPercent(row.complaint_rate)}
                        </span>
                      </Td>
                      <Td align="right" className="font-semibold">
                        {formatScore(row.health_score)}
                        {!row.confident && row.health_score !== null && (
                          <span
                            className="ml-1 text-xs text-amber-700"
                            title={`Only ${row.feedback_count} feedback entries - treat as indicative`}
                          >
                            *
                          </span>
                        )}
                      </Td>
                      <Td>
                        <HealthBadge score={row.health_score} />
                      </Td>
                      <Td>
                        <TrendBadge status={row.trend_status} change={row.rating_change_pct} />
                      </Td>
                      <Td>{row.top_issue ?? "-"}</Td>
                      <Td>{row.worst_time_slot ?? "-"}</Td>
                    </tr>
                  ))}
                </TableShell>
              )
            }
          </AsyncSection>
        </Card>
      </div>
    </>
  );
}
