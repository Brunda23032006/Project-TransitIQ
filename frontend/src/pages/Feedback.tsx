import { useEffect, useRef, useState } from "react";

import { Card, EmptyState, PageHeader, Pill, SeverityBadge } from "../components/ui";
import { formatPercent } from "../components/format";
import { api, describeError, useApi } from "../services/api";
import type { Classification, FeedbackCategoryKey, SeverityKey } from "../types";

const RATING_FIELDS = [
  { key: "overall_rating", label: "Overall experience" },
  { key: "punctuality_rating", label: "Punctuality" },
  { key: "cleanliness_rating", label: "Cleanliness" },
  { key: "crowding_rating", label: "Crowding" },
  { key: "driver_behavior_rating", label: "Driver behaviour" },
] as const;

const CATEGORY_OPTIONS: { value: FeedbackCategoryKey; label: string }[] = [
  { value: "crowding", label: "Crowding" },
  { value: "punctuality", label: "Punctuality" },
  { value: "cleanliness", label: "Cleanliness" },
  { value: "service_driver", label: "Service/Driver" },
  { value: "route_stop", label: "Route/Stop" },
  { value: "other", label: "Other" },
];

type Ratings = Record<(typeof RATING_FIELDS)[number]["key"], number>;

const DEFAULT_RATINGS: Ratings = {
  overall_rating: 3,
  punctuality_rating: 3,
  cleanliness_rating: 3,
  crowding_rating: 3,
  driver_behavior_rating: 3,
};

/** Mirrors backend/app/analytics/severity.py so the form can preview the result. */
function previewSeverity(ratings: Ratings): SeverityKey {
  if (ratings.overall_rating > 2) return "low";
  const lowCount = Object.values(ratings).filter((value) => value <= 2).length;
  if (lowCount <= 2) return "medium";
  if (lowCount <= 4) return "high";
  return "critical";
}

function StarRating({
  value,
  onChange,
  name,
}: {
  value: number;
  onChange: (value: number) => void;
  name: string;
}) {
  return (
    <div className="flex items-center gap-1" role="radiogroup" aria-label={name}>
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          role="radio"
          aria-checked={value === star}
          aria-label={`${star} out of 5`}
          onClick={() => onChange(star)}
          className="rounded p-0.5 text-2xl leading-none transition-transform hover:scale-110"
          style={{ color: star <= value ? "#eda100" : "#d7d5ce" }}
        >
          ★
        </button>
      ))}
      <span className="tabular ml-2 text-sm font-semibold text-slate-600">{value}/5</span>
    </div>
  );
}

export default function Feedback() {
  const routes = useApi(() => api.listRoutes({ active: true, limit: 200 }), []);
  const aiStatus = useApi(() => api.aiStatus(), []);

  const [routeId, setRouteId] = useState<string>("");
  const [tripId, setTripId] = useState<string>("");
  const [ratings, setRatings] = useState<Ratings>(DEFAULT_RATINGS);
  const [comment, setComment] = useState("");
  const [overrideCategory, setOverrideCategory] = useState<FeedbackCategoryKey | "">("");

  const [prediction, setPrediction] = useState<Classification | null>(null);
  const [predicting, setPredicting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const debounceRef = useRef<number | undefined>(undefined);

  // Recent trips on the chosen route, so feedback can be tied to an actual run.
  const trips = useApi(
    () => (routeId ? api.listTrips({ route_id: Number(routeId), limit: 25 }) : Promise.resolve(null)),
    [routeId],
  );

  useEffect(() => {
    if (routes.data && routes.data.items.length > 0 && !routeId) {
      setRouteId(String(routes.data.items[0].id));
    }
  }, [routes.data, routeId]);

  // Preview the classification as the passenger types, debounced so we are not
  // firing a request per keystroke.
  useEffect(() => {
    window.clearTimeout(debounceRef.current);
    const text = comment.trim();

    if (text.length < 8) {
      setPrediction(null);
      setPredicting(false);
      return;
    }

    setPredicting(true);
    debounceRef.current = window.setTimeout(async () => {
      try {
        setPrediction(await api.classify(text));
      } catch {
        // A failed preview is not worth showing an error for - the category is
        // decided server-side on submit regardless.
        setPrediction(null);
      } finally {
        setPredicting(false);
      }
    }, 450);

    return () => window.clearTimeout(debounceRef.current);
  }, [comment]);

  const severityPreview = previewSeverity(ratings);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!routeId) {
      setError("Choose a route before submitting.");
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccess(null);

    try {
      const created = await api.submitFeedback({
        route_id: Number(routeId),
        trip_id: tripId ? Number(tripId) : null,
        ...ratings,
        comment: comment.trim() || null,
        category: overrideCategory || null,
      });

      const categoryLabel =
        CATEGORY_OPTIONS.find((option) => option.value === created.category)?.label ??
        created.category;
      const how =
        created.classified_by === "manual"
          ? "as you selected"
          : created.classified_by === "model"
            ? "by the AI classifier"
            : "by the keyword rules";

      setSuccess(
        `Submitted. Categorised as ${categoryLabel} ${how}, severity ${created.severity}. The dashboard will include it immediately.`,
      );
      setRatings(DEFAULT_RATINGS);
      setComment("");
      setTripId("");
      setOverrideCategory("");
      setPrediction(null);
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setSubmitting(false);
    }
  }

  if (routes.data && routes.data.items.length === 0) {
    return (
      <>
        <PageHeader title="Passenger Feedback" />
        <EmptyState
          title="No active routes"
          description="Seed the database or create a route before collecting feedback."
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Passenger Feedback"
        description="Rate a journey across five dimensions. The category is predicted from your comment, and you can override it."
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <form className="lg:col-span-2" onSubmit={handleSubmit}>
          <Card title="Your journey">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="field-label" htmlFor="route">
                  Route
                </label>
                <select
                  id="route"
                  className="input"
                  value={routeId}
                  onChange={(event) => {
                    setRouteId(event.target.value);
                    setTripId("");
                  }}
                  required
                >
                  {routes.data?.items.map((route) => (
                    <option key={route.id} value={route.id}>
                      Route {route.route_number} - {route.route_name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="field-label" htmlFor="trip">
                  Trip <span className="font-normal text-slate-500">(optional)</span>
                </label>
                <select
                  id="trip"
                  className="input"
                  value={tripId}
                  onChange={(event) => setTripId(event.target.value)}
                >
                  <option value="">Not specified</option>
                  {trips.data?.items.map((trip) => (
                    <option key={trip.id} value={trip.id}>
                      {new Date(trip.scheduled_departure).toLocaleString(undefined, {
                        day: "2-digit",
                        month: "short",
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                      {trip.departure_delay_minutes
                        ? ` (+${trip.departure_delay_minutes}m)`
                        : ""}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-6 space-y-4">
              {RATING_FIELDS.map((field) => (
                <div
                  key={field.key}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 last:border-0"
                >
                  <span className="text-sm font-medium">{field.label}</span>
                  <StarRating
                    name={field.label}
                    value={ratings[field.key]}
                    onChange={(value) =>
                      setRatings((current) => ({ ...current, [field.key]: value }))
                    }
                  />
                </div>
              ))}
            </div>

            <div className="mt-5">
              <label className="field-label" htmlFor="comment">
                Comment <span className="font-normal text-slate-500">(optional)</span>
              </label>
              <textarea
                id="comment"
                className="input min-h-24"
                placeholder="e.g. The bus is always packed after 6 PM."
                maxLength={2000}
                value={comment}
                onChange={(event) => setComment(event.target.value)}
              />
              <p className="mt-1 text-xs text-slate-500">{comment.length}/2000</p>
            </div>

            <div className="mt-4">
              <label className="field-label" htmlFor="category">
                Category override{" "}
                <span className="font-normal text-slate-500">
                  (leave blank to use the automatic classification)
                </span>
              </label>
              <select
                id="category"
                className="input"
                value={overrideCategory}
                onChange={(event) =>
                  setOverrideCategory(event.target.value as FeedbackCategoryKey | "")
                }
              >
                <option value="">Classify automatically</option>
                {CATEGORY_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            {error && (
              <p className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>
            )}
            {success && (
              <p className="mt-4 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-900">
                {success}
              </p>
            )}

            <div className="mt-5 flex gap-2">
              <button type="submit" className="btn btn-primary" disabled={submitting}>
                {submitting ? "Submitting..." : "Submit feedback"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setRatings(DEFAULT_RATINGS);
                  setComment("");
                  setOverrideCategory("");
                  setPrediction(null);
                  setError(null);
                  setSuccess(null);
                }}
              >
                Clear
              </button>
            </div>
          </Card>
        </form>

        <div className="space-y-4">
          <Card title="Live classification" subtitle="Updates as you type.">
            {aiStatus.data && (
              <p className="mb-3 text-xs text-slate-500">
                {aiStatus.data.active_strategy === "model"
                  ? `Trained model active, minimum confidence ${formatPercent(aiStatus.data.min_confidence)}.`
                  : "Model unavailable - keyword rules are being used instead."}
              </p>
            )}

            {comment.trim().length < 8 ? (
              <p className="text-sm text-slate-500">
                Type at least 8 characters to see the predicted category.
              </p>
            ) : predicting ? (
              <p className="text-sm text-slate-500">Classifying...</p>
            ) : prediction ? (
              <div>
                <p className="text-lg font-semibold">{prediction.label}</p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <Pill tone="brand">
                    {prediction.source === "model" ? "Predicted by model" : "Matched by rules"}
                  </Pill>
                  {prediction.confidence !== null && (
                    <Pill>Confidence {formatPercent(prediction.confidence)}</Pill>
                  )}
                </div>
                {overrideCategory && (
                  <p className="mt-3 rounded bg-amber-50 px-3 py-2 text-xs text-amber-900">
                    You have chosen an override, so this prediction will not be used.
                  </p>
                )}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No prediction available.</p>
            )}
          </Card>

          <Card title="Severity preview" subtitle="Derived from your ratings, not your comment.">
            <div className="flex items-center gap-3">
              <SeverityBadge severity={severityPreview} />
              <span className="text-sm text-slate-600">
                {severityPreview === "low"
                  ? "Not counted as a complaint"
                  : `${Object.values(ratings).filter((value) => value <= 2).length} of 5 ratings are 2 or below`}
              </span>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-slate-500">
              A journey counts as a complaint when the overall rating is 2 or below. Severity
              then grades how many of the five dimensions are also low.
            </p>
          </Card>
        </div>
      </div>
    </>
  );
}
