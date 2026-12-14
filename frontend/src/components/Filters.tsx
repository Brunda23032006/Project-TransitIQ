import { Card } from "./ui";
import type { AnalyticsFilters } from "../services/api";
import type { Route } from "../types";

export const CATEGORY_OPTIONS = [
  { value: "crowding", label: "Crowding" },
  { value: "punctuality", label: "Punctuality" },
  { value: "cleanliness", label: "Cleanliness" },
  { value: "service_driver", label: "Service/Driver" },
  { value: "route_stop", label: "Route/Stop" },
  { value: "other", label: "Other" },
];

export const SEVERITY_OPTIONS = [
  { value: "low", label: "Low (not a complaint)" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export const TIME_SLOT_OPTIONS = [
  { value: "06_08", label: "6-8 AM" },
  { value: "08_10", label: "8-10 AM" },
  { value: "10_13", label: "10 AM-1 PM" },
  { value: "13_16", label: "1-4 PM" },
  { value: "16_19", label: "4-7 PM" },
  { value: "19_22", label: "7-10 PM" },
  { value: "22_06", label: "10 PM-6 AM" },
];

const PRESETS = [
  { label: "Last 30 days", days: 30 },
  { label: "Last 90 days", days: 90 },
  { label: "All time", days: 0 },
];

/** The form state: strings straight from the inputs, "" meaning "not set". */
export interface FilterValues {
  routeId: string;
  category: string;
  severity: string;
  startDate: string;
  endDate: string;
}

export const EMPTY_FILTERS: FilterValues = {
  routeId: "",
  category: "",
  severity: "",
  startDate: "",
  endDate: "",
};

/** Turns the form state into the query parameters the analytics endpoints take. */
export function toAnalyticsFilters(values: FilterValues): AnalyticsFilters {
  return {
    route_id: values.routeId ? Number(values.routeId) : null,
    category: values.category || null,
    severity: values.severity || null,
    // Dates arrive as YYYY-MM-DD; widen to cover the whole end day.
    start_date: values.startDate ? `${values.startDate}T00:00:00` : null,
    end_date: values.endDate ? `${values.endDate}T23:59:59` : null,
  };
}

export function countActive(values: FilterValues): number {
  return Object.values(values).filter(Boolean).length;
}

function isoDaysAgo(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return date.toISOString().slice(0, 10);
}

/**
 * Route / category / severity / date-range filters shared by the analytics
 * pages. Controlled: the parent owns the state and re-queries on change.
 */
export default function Filters({
  values,
  onChange,
  routes,
  idPrefix = "filter",
  severityOptions = SEVERITY_OPTIONS,
}: {
  values: FilterValues;
  onChange: (values: FilterValues) => void;
  routes: Route[] | undefined;
  idPrefix?: string;
  severityOptions?: { value: string; label: string }[];
}) {
  const active = countActive(values);

  function set<K extends keyof FilterValues>(key: K, value: FilterValues[K]) {
    onChange({ ...values, [key]: value });
  }

  return (
    <Card
      title="Filters"
      subtitle={active > 0 ? `${active} filter(s) applied` : "No filters applied"}
      action={
        <button type="button" className="btn btn-secondary" onClick={() => onChange(EMPTY_FILTERS)}>
          Reset
        </button>
      }
      className="mb-4"
    >
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-route`}>
            Route
          </label>
          <select
            id={`${idPrefix}-route`}
            className="input"
            value={values.routeId}
            onChange={(event) => set("routeId", event.target.value)}
          >
            <option value="">All routes</option>
            {routes?.map((route) => (
              <option key={route.id} value={route.id}>
                Route {route.route_number}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-category`}>
            Category
          </label>
          <select
            id={`${idPrefix}-category`}
            className="input"
            value={values.category}
            onChange={(event) => set("category", event.target.value)}
          >
            <option value="">All categories</option>
            {CATEGORY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-severity`}>
            Severity
          </label>
          <select
            id={`${idPrefix}-severity`}
            className="input"
            value={values.severity}
            onChange={(event) => set("severity", event.target.value)}
          >
            <option value="">All severities</option>
            {severityOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-start`}>
            From
          </label>
          <input
            id={`${idPrefix}-start`}
            type="date"
            className="input"
            value={values.startDate}
            onChange={(event) => set("startDate", event.target.value)}
          />
        </div>
        <div>
          <label className="field-label" htmlFor={`${idPrefix}-end`}>
            To
          </label>
          <input
            id={`${idPrefix}-end`}
            type="date"
            className="input"
            value={values.endDate}
            onChange={(event) => set("endDate", event.target.value)}
          />
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            className="btn btn-secondary px-3 py-1 text-xs"
            onClick={() =>
              onChange({ ...values, startDate: preset.days ? isoDaysAgo(preset.days) : "", endDate: "" })
            }
          >
            {preset.label}
          </button>
        ))}
      </div>
    </Card>
  );
}
