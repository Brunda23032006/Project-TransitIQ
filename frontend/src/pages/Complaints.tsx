import { useState } from "react";

import {
  AsyncSection,
  Card,
  EmptyState,
  PageHeader,
  Pill,
  SeverityBadge,
  TableShell,
  Td,
  Th,
} from "../components/ui";
import { CATEGORY_OPTIONS, SEVERITY_OPTIONS, TIME_SLOT_OPTIONS } from "../components/Filters";
import { formatCount, formatDateTime } from "../components/format";
import { api, useApi } from "../services/api";
import type { FeedbackCategoryKey, SeverityKey } from "../types";

// The explorer needs a time-slot and comment-search filter on top of the
// shared analytics filters, so it lays out its own form from the same options.
const CATEGORIES = [{ value: "", label: "All categories" }, ...CATEGORY_OPTIONS];
const SEVERITIES = [{ value: "", label: "All severities" }, ...SEVERITY_OPTIONS];
const TIME_SLOTS = [{ value: "", label: "All times" }, ...TIME_SLOT_OPTIONS];

const PAGE_SIZE = 25;

export default function Complaints() {
  const [routeId, setRouteId] = useState("");
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("");
  const [timeSlot, setTimeSlot] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [complaintsOnly, setComplaintsOnly] = useState(true);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);

  // Registration Modal State
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [formRouteId, setFormRouteId] = useState("");
  const [formOverallRating, setFormOverallRating] = useState(2);
  const [formPunctuality, setFormPunctuality] = useState(2);
  const [formCleanliness, setFormCleanliness] = useState(3);
  const [formCrowding, setFormCrowding] = useState(2);
  const [formDriverBehavior, setFormDriverBehavior] = useState(3);
  const [formComment, setFormComment] = useState("");
  const [formCategory, setFormCategory] = useState("");
  const [formSeverity, setFormSeverity] = useState("");
  const [aiPreview, setAiPreview] = useState<{
    category: string;
    source: string;
    confidence: number | null;
  } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [actionMessage, setActionMessage] = useState<{ text: string; tone: "success" | "error" } | null>(null);

  const routes = useApi(() => api.listRoutes({ limit: 200 }), []);

  const feedback = useApi(
    () =>
      api.listFeedback({
        route_id: routeId ? Number(routeId) : null,
        category: category || null,
        severity: severity || null,
        time_slot: timeSlot || null,
        complaints_only: complaintsOnly,
        search: search || null,
        // Dates arrive as YYYY-MM-DD; widen to cover the whole end day.
        start_date: startDate ? `${startDate}T00:00:00` : null,
        end_date: endDate ? `${endDate}T23:59:59` : null,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    [routeId, category, severity, timeSlot, complaintsOnly, search, startDate, endDate, page],
  );

  // Any filter change must return to the first page, or the view can look empty.
  function updateFilter(setter: (value: string) => void) {
    return (value: string) => {
      setter(value);
      setPage(0);
    };
  }

  function resetFilters() {
    setRouteId("");
    setCategory("");
    setSeverity("");
    setTimeSlot("");
    setStartDate("");
    setEndDate("");
    setSearch("");
    setComplaintsOnly(true);
    setPage(0);
  }

  const handleTestAiClassify = async () => {
    if (!formComment.trim()) return;
    try {
      const res = await api.classify(formComment.trim());
      setAiPreview({
        category: res.category,
        source: res.source,
        confidence: res.confidence,
      });
    } catch {
      // Ignore preview errors
    }
  };

  const handleRegisterComplaint = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formRouteId) {
      alert("Please select a route.");
      return;
    }

    setIsSubmitting(true);
    try {
      await api.submitFeedback({
        route_id: Number(formRouteId),
        overall_rating: Number(formOverallRating),
        punctuality_rating: Number(formPunctuality),
        cleanliness_rating: Number(formCleanliness),
        crowding_rating: Number(formCrowding),
        driver_behavior_rating: Number(formDriverBehavior),
        comment: formComment.trim() || undefined,
        category: (formCategory as FeedbackCategoryKey) || undefined,
        severity: (formSeverity as SeverityKey) || undefined,
      });

      setShowRegisterModal(false);
      setFormComment("");
      setFormCategory("");
      setFormSeverity("");
      setAiPreview(null);
      feedback.reload();
      setActionMessage({
        text: "Complaint successfully registered! Real-time AI classification and incident clustering executed.",
        tone: "success",
      });
      setTimeout(() => setActionMessage(null), 6000);
    } catch (err: any) {
      alert(`Failed to register complaint: ${err.response?.data?.detail || err.message}`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteFeedback = async (id: number) => {
    if (!window.confirm(`Are you sure you want to delete feedback #${id}? This action cannot be undone.`)) {
      return;
    }

    try {
      await api.deleteFeedback(id);
      feedback.reload();
      setActionMessage({
        text: `Feedback #${id} deleted successfully.`,
        tone: "success",
      });
      setTimeout(() => setActionMessage(null), 4000);
    } catch (err: any) {
      alert(`Failed to delete feedback: ${err.response?.data?.detail || err.message}`);
    }
  };

  const activeFilters = [routeId, category, severity, timeSlot, startDate, endDate, search].filter(
    Boolean,
  ).length;

  return (
    <>
      <PageHeader
        title="Complaint Explorer"
        description="Every feedback entry, filterable by route, category, severity, time window and date."
        action={
          <button
            type="button"
            className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 transition-colors"
            onClick={() => {
              if (routes.data?.items?.length && !formRouteId) {
                setFormRouteId(String(routes.data.items[0].id));
              }
              setShowRegisterModal(true);
            }}
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 4v16m8-8H4" />
            </svg>
            Register Complaint
          </button>
        }
      />

      {actionMessage && (
        <div
          className={`mb-4 rounded-xl p-4 text-sm font-medium border transition-all ${
            actionMessage.tone === "success"
              ? "bg-emerald-50 border-emerald-200 text-emerald-800"
              : "bg-red-50 border-red-200 text-red-800"
          }`}
        >
          {actionMessage.text}
        </div>
      )}

      <Card
        title="Filters"
        subtitle={activeFilters > 0 ? `${activeFilters} filter(s) applied` : "No filters applied"}
        action={
          <button type="button" className="btn btn-secondary" onClick={resetFilters}>
            Reset
          </button>
        }
        className="mb-4"
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="field-label" htmlFor="filter-route">
              Route
            </label>
            <select
              id="filter-route"
              className="input"
              value={routeId}
              onChange={(event) => updateFilter(setRouteId)(event.target.value)}
            >
              <option value="">All routes</option>
              {routes.data?.items.map((route) => (
                <option key={route.id} value={route.id}>
                  Route {route.route_number} ({route.origin} → {route.destination})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="filter-category">
              Category
            </label>
            <select
              id="filter-category"
              className="input"
              value={category}
              onChange={(event) => updateFilter(setCategory)(event.target.value)}
            >
              {CATEGORIES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="filter-severity">
              Severity
            </label>
            <select
              id="filter-severity"
              className="input"
              value={severity}
              onChange={(event) => updateFilter(setSeverity)(event.target.value)}
            >
              {SEVERITIES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="filter-slot">
              Time slot
            </label>
            <select
              id="filter-slot"
              className="input"
              value={timeSlot}
              onChange={(event) => updateFilter(setTimeSlot)(event.target.value)}
            >
              {TIME_SLOTS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="field-label" htmlFor="filter-start">
              From
            </label>
            <input
              id="filter-start"
              type="date"
              className="input"
              value={startDate}
              onChange={(event) => updateFilter(setStartDate)(event.target.value)}
            />
          </div>

          <div>
            <label className="field-label" htmlFor="filter-end">
              To
            </label>
            <input
              id="filter-end"
              type="date"
              className="input"
              value={endDate}
              onChange={(event) => updateFilter(setEndDate)(event.target.value)}
            />
          </div>

          <div className="lg:col-span-2">
            <label className="field-label" htmlFor="filter-search">
              Search comments
            </label>
            <input
              id="filter-search"
              type="search"
              className="input"
              placeholder="e.g. packed, late, driver"
              value={search}
              onChange={(event) => updateFilter(setSearch)(event.target.value)}
            />
          </div>
        </div>

        <label className="mt-3 flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={complaintsOnly}
            onChange={(event) => {
              setComplaintsOnly(event.target.checked);
              setPage(0);
            }}
          />
          Complaints only (exclude feedback rated 3 or better overall)
        </label>
      </Card>

      <AsyncSection state={feedback} loadingHeight={320}>
        {(data) => (
          <Card
            title={`${formatCount(data.total)} entries`}
            subtitle={
              data.total === 0
                ? undefined
                : `Showing ${data.offset + 1}-${data.offset + data.items.length}`
            }
          >
            {data.items.length === 0 ? (
              <EmptyState
                title="Nothing matches these filters"
                description="Try clearing a filter or widening the date range."
                action={
                  <button type="button" className="btn btn-secondary" onClick={resetFilters}>
                    Reset filters
                  </button>
                }
              />
            ) : (
              <>
                <TableShell
                  head={
                    <>
                      <Th>Date</Th>
                      <Th>Route</Th>
                      <Th>Trip</Th>
                      <Th>Category</Th>
                      <Th>Severity</Th>
                      <Th align="right">Rating</Th>
                      <Th>Comment</Th>
                      <Th>Source</Th>
                      <Th align="right">Actions</Th>
                    </>
                  }
                >
                  {data.items.map((row) => (
                    <tr key={row.id} className="border-b border-slate-100 last:border-0 align-top">
                      <Td>
                        <span className="whitespace-nowrap">{formatDateTime(row.submitted_at)}</span>
                        <span className="block text-xs text-slate-500">{row.time_slot_label}</span>
                      </Td>
                      <Td>
                        <span className="font-medium">Route {row.route_number}</span>
                      </Td>
                      <Td>{row.trip_id ?? "-"}</Td>
                      <Td>{CATEGORIES.find((c) => c.value === row.category)?.label ?? row.category}</Td>
                      <Td>
                        <SeverityBadge severity={row.severity} />
                      </Td>
                      <Td align="right">{row.overall_rating}/5</Td>
                      <Td className="max-w-md">
                        <span className="text-slate-700">{row.comment ?? "-"}</span>
                      </Td>
                      <Td>
                        <Pill tone={row.classified_by === "manual" ? "neutral" : "brand"}>
                          {row.classified_by === "model"
                            ? "AI"
                            : row.classified_by === "rules"
                              ? "Rules"
                              : "Manual"}
                        </Pill>
                      </Td>
                      <Td align="right">
                        <button
                          type="button"
                          className="inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 transition-colors"
                          onClick={() => handleDeleteFeedback(row.id)}
                          title={`Delete complaint #${row.id}`}
                        >
                          <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                          </svg>
                          Delete
                        </button>
                      </Td>
                    </tr>
                  ))}
                </TableShell>

                <div className="mt-4 flex items-center justify-between">
                  <p className="text-sm text-slate-500">
                    Page {page + 1} of {Math.max(1, Math.ceil(data.total / PAGE_SIZE))}
                  </p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={page === 0}
                      onClick={() => setPage((current) => Math.max(0, current - 1))}
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={!data.has_more}
                      onClick={() => setPage((current) => current + 1)}
                    >
                      Next
                    </button>
                  </div>
                </div>
              </>
            )}
          </Card>
        )}
      </AsyncSection>

      {/* Register Complaint Modal */}
      {showRegisterModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-xs">
          <div className="relative w-full max-w-2xl rounded-2xl bg-white p-6 shadow-xl border border-slate-200 max-h-[92vh] overflow-y-auto">
            <div className="flex items-start justify-between pb-4 border-b border-slate-100">
              <div>
                <h3 className="text-lg font-bold text-slate-900">Register New Complaint</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Record passenger feedback. Auto-classified with AI &amp; correlated into operational incidents.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowRegisterModal(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors"
              >
                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            </div>

            <form onSubmit={handleRegisterComplaint} className="mt-4 space-y-4">
              {/* Route Selection */}
              <div>
                <label className="field-label" htmlFor="reg-route">
                  Affected Route *
                </label>
                <select
                  id="reg-route"
                  className="input w-full"
                  value={formRouteId}
                  onChange={(e) => setFormRouteId(e.target.value)}
                  required
                >
                  <option value="">Select bus route...</option>
                  {routes.data?.items.map((route) => (
                    <option key={route.id} value={route.id}>
                      Route {route.route_number} ({route.origin} → {route.destination})
                    </option>
                  ))}
                </select>
              </div>

              {/* Overall Rating */}
              <div>
                <label className="field-label">Overall Rating (1 = Severe Complaint, 5 = Excellent)</label>
                <div className="flex gap-2 mt-1">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      type="button"
                      onClick={() => setFormOverallRating(star)}
                      className={`flex-1 py-2 rounded-lg text-sm font-semibold transition-all ${
                        formOverallRating === star
                          ? star <= 2
                            ? "bg-red-600 text-white shadow-xs"
                            : star === 3
                              ? "bg-amber-500 text-white shadow-xs"
                              : "bg-emerald-600 text-white shadow-xs"
                          : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                      }`}
                    >
                      {star} ★
                    </button>
                  ))}
                </div>
              </div>

              {/* Passenger Comment */}
              <div>
                <div className="flex items-center justify-between">
                  <label className="field-label" htmlFor="reg-comment">
                    Complaint Comment / Passenger Feedback
                  </label>
                  <button
                    type="button"
                    onClick={handleTestAiClassify}
                    className="text-xs text-blue-600 hover:text-blue-800 font-semibold"
                  >
                    ⚡ Test AI Classification
                  </button>
                </div>
                <textarea
                  id="reg-comment"
                  className="input w-full mt-1"
                  rows={3}
                  placeholder="e.g. Bus arrived 35 minutes late at Vijayanagar stop and was completely packed, passengers could not board."
                  value={formComment}
                  onChange={(e) => {
                    setFormComment(e.target.value);
                    if (aiPreview) setAiPreview(null);
                  }}
                  onBlur={handleTestAiClassify}
                />
                {aiPreview && (
                  <div className="mt-1.5 flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-xs text-blue-800 border border-blue-100">
                    <span className="font-bold">AI Prediction:</span>
                    <span className="capitalize">{aiPreview.category.replace("_", " ")}</span>
                    <span className="text-blue-600">
                      ({aiPreview.source === "model" ? "ML Classifier" : "Rules"}, confidence:{" "}
                      {aiPreview.confidence ? `${Math.round(aiPreview.confidence * 100)}%` : "N/A"})
                    </span>
                  </div>
                )}
              </div>

              {/* Category & Severity Overrides */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="field-label" htmlFor="reg-cat">
                    Category (Optional Override)
                  </label>
                  <select
                    id="reg-cat"
                    className="input w-full"
                    value={formCategory}
                    onChange={(e) => setFormCategory(e.target.value)}
                  >
                    <option value="">Auto-predict with AI</option>
                    {CATEGORY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="field-label" htmlFor="reg-sev">
                    Severity (Optional Override)
                  </label>
                  <select
                    id="reg-sev"
                    className="input w-full"
                    value={formSeverity}
                    onChange={(e) => setFormSeverity(e.target.value)}
                  >
                    <option value="">Auto-derive from ratings</option>
                    {SEVERITY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {/* Detailed Service Ratings */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700 block mb-2">
                  Detailed Service Breakdown (1-5)
                </span>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <div>
                    <label className="text-[11px] font-medium text-slate-600 block">Punctuality</label>
                    <select
                      className="input mt-1 w-full text-xs"
                      value={formPunctuality}
                      onChange={(e) => setFormPunctuality(Number(e.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((v) => (
                        <option key={v} value={v}>
                          {v} / 5
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-600 block">Cleanliness</label>
                    <select
                      className="input mt-1 w-full text-xs"
                      value={formCleanliness}
                      onChange={(e) => setFormCleanliness(Number(e.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((v) => (
                        <option key={v} value={v}>
                          {v} / 5
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-600 block">Crowding</label>
                    <select
                      className="input mt-1 w-full text-xs"
                      value={formCrowding}
                      onChange={(e) => setFormCrowding(Number(e.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((v) => (
                        <option key={v} value={v}>
                          {v} / 5
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-600 block">Driver Behavior</label>
                    <select
                      className="input mt-1 w-full text-xs"
                      value={formDriverBehavior}
                      onChange={(e) => setFormDriverBehavior(Number(e.target.value))}
                    >
                      {[1, 2, 3, 4, 5].map((v) => (
                        <option key={v} value={v}>
                          {v} / 5
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              {/* Actions */}
              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowRegisterModal(false)}
                  disabled={isSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? "Registering..." : "Submit Complaint"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
