import { useEffect, useState } from "react";

import {
  AsyncSection,
  Card,
  EmptyState,
  PageHeader,
  Pill,
  TableShell,
  Td,
  Th,
} from "../components/ui";
import { formatDateTime } from "../components/format";
import { api, describeError, useApi } from "../services/api";
import type { Trip, TripStatus } from "../types";

const STATUSES: TripStatus[] = ["scheduled", "completed", "delayed", "cancelled"];

const STATUS_TONE: Record<TripStatus, { bg: string; text: string }> = {
  scheduled: { bg: "#ecebe6", text: "#52514e" },
  completed: { bg: "#e6f6e6", text: "#0b5c0b" },
  delayed: { bg: "#fdf3d9", text: "#7a5200" },
  cancelled: { bg: "#fae4e4", text: "#8f2020" },
};

/** <input type="datetime-local"> needs YYYY-MM-DDTHH:mm with no timezone. */
function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

const PAGE_SIZE = 25;

export default function Trips() {
  const routes = useApi(() => api.listRoutes({ limit: 200 }), []);
  const buses = useApi(() => api.listBuses({ limit: 200 }), []);

  const [filterRoute, setFilterRoute] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [page, setPage] = useState(0);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({
    route_id: "",
    bus_id: "",
    scheduled_departure: "",
    scheduled_arrival: "",
    actual_departure: "",
    actual_arrival: "",
    status: "scheduled" as TripStatus,
  });
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const trips = useApi(
    () =>
      api.listTrips({
        route_id: filterRoute ? Number(filterRoute) : null,
        status: filterStatus || null,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    [filterRoute, filterStatus, page],
  );

  useEffect(() => {
    if (routes.data && routes.data.items.length > 0 && !form.route_id) {
      setForm((current) => ({ ...current, route_id: String(routes.data!.items[0].id) }));
    }
  }, [routes.data, form.route_id]);

  function resetForm() {
    setEditingId(null);
    setForm({
      route_id: routes.data?.items[0] ? String(routes.data.items[0].id) : "",
      bus_id: "",
      scheduled_departure: "",
      scheduled_arrival: "",
      actual_departure: "",
      actual_arrival: "",
      status: "scheduled",
    });
    setError(null);
  }

  function startEdit(trip: Trip) {
    setEditingId(trip.id);
    setForm({
      route_id: String(trip.route_id),
      bus_id: trip.bus_id ? String(trip.bus_id) : "",
      scheduled_departure: toLocalInput(trip.scheduled_departure),
      scheduled_arrival: toLocalInput(trip.scheduled_arrival),
      actual_departure: toLocalInput(trip.actual_departure),
      actual_arrival: toLocalInput(trip.actual_arrival),
      status: trip.status,
    });
    setError(null);
    setNotice(null);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);

    const payload = {
      route_id: Number(form.route_id),
      bus_id: form.bus_id ? Number(form.bus_id) : null,
      scheduled_departure: form.scheduled_departure,
      scheduled_arrival: form.scheduled_arrival,
      actual_departure: form.actual_departure || null,
      actual_arrival: form.actual_arrival || null,
      status: form.status,
    };

    try {
      if (editingId !== null) {
        await api.updateTrip(editingId, payload);
        setNotice(`Trip ${editingId} updated.`);
      } else {
        const created = await api.createTrip(payload);
        setNotice(`Trip ${created.id} created.`);
      }
      resetForm();
      trips.reload();
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(trip: Trip) {
    if (!window.confirm(`Delete trip ${trip.id}? Feedback linked to it will be unlinked.`)) return;
    try {
      await api.deleteTrip(trip.id);
      setNotice(`Trip ${trip.id} deleted.`);
      if (editingId === trip.id) resetForm();
      trips.reload();
    } catch (caught) {
      setError(describeError(caught));
    }
  }

  const routeNumber = (routeId: number) =>
    routes.data?.items.find((route) => route.id === routeId)?.route_number ?? routeId;

  return (
    <>
      <PageHeader
        title="Trips"
        description="Scheduled and actual running times. Delay is computed from the difference, never stored."
      />

      <div className="grid gap-4 xl:grid-cols-3">
        <form className="xl:col-span-1" onSubmit={handleSubmit}>
          <Card title={editingId !== null ? `Edit trip ${editingId}` : "New trip"}>
            <div className="space-y-3">
              <div>
                <label className="field-label" htmlFor="trip_route">
                  Route
                </label>
                <select
                  id="trip_route"
                  className="input"
                  required
                  value={form.route_id}
                  onChange={(event) => setForm({ ...form, route_id: event.target.value })}
                >
                  {routes.data?.items.map((route) => (
                    <option key={route.id} value={route.id}>
                      Route {route.route_number}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="field-label" htmlFor="trip_bus">
                  Bus
                </label>
                <select
                  id="trip_bus"
                  className="input"
                  value={form.bus_id}
                  onChange={(event) => setForm({ ...form, bus_id: event.target.value })}
                >
                  <option value="">Unassigned</option>
                  {buses.data?.items.map((bus) => (
                    <option key={bus.id} value={bus.id}>
                      {bus.registration_number} ({bus.model})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="field-label" htmlFor="sched_dep">
                  Scheduled departure
                </label>
                <input
                  id="sched_dep"
                  type="datetime-local"
                  className="input"
                  required
                  value={form.scheduled_departure}
                  onChange={(event) =>
                    setForm({ ...form, scheduled_departure: event.target.value })
                  }
                />
              </div>

              <div>
                <label className="field-label" htmlFor="sched_arr">
                  Scheduled arrival
                </label>
                <input
                  id="sched_arr"
                  type="datetime-local"
                  className="input"
                  required
                  value={form.scheduled_arrival}
                  onChange={(event) => setForm({ ...form, scheduled_arrival: event.target.value })}
                />
              </div>

              <div>
                <label className="field-label" htmlFor="actual_dep">
                  Actual departure <span className="font-normal text-slate-500">(optional)</span>
                </label>
                <input
                  id="actual_dep"
                  type="datetime-local"
                  className="input"
                  value={form.actual_departure}
                  onChange={(event) => setForm({ ...form, actual_departure: event.target.value })}
                />
              </div>

              <div>
                <label className="field-label" htmlFor="actual_arr">
                  Actual arrival <span className="font-normal text-slate-500">(optional)</span>
                </label>
                <input
                  id="actual_arr"
                  type="datetime-local"
                  className="input"
                  value={form.actual_arrival}
                  onChange={(event) => setForm({ ...form, actual_arrival: event.target.value })}
                />
              </div>

              <div>
                <label className="field-label" htmlFor="trip_status">
                  Status
                </label>
                <select
                  id="trip_status"
                  className="input"
                  value={form.status}
                  onChange={(event) =>
                    setForm({ ...form, status: event.target.value as TripStatus })
                  }
                >
                  {STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {status}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {error && (
              <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>
            )}
            {notice && !error && (
              <p className="mt-3 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-900">
                {notice}
              </p>
            )}

            <div className="mt-4 flex gap-2">
              <button type="submit" className="btn btn-primary" disabled={saving}>
                {saving ? "Saving..." : editingId !== null ? "Save changes" : "Create trip"}
              </button>
              <button type="button" className="btn btn-secondary" onClick={resetForm}>
                {editingId !== null ? "Cancel" : "Clear"}
              </button>
            </div>
          </Card>
        </form>

        <div className="xl:col-span-2">
          <Card
            title="Trips"
            action={
              <div className="flex gap-2">
                <select
                  className="input w-auto py-1 text-xs"
                  value={filterRoute}
                  onChange={(event) => {
                    setFilterRoute(event.target.value);
                    setPage(0);
                  }}
                  aria-label="Filter by route"
                >
                  <option value="">All routes</option>
                  {routes.data?.items.map((route) => (
                    <option key={route.id} value={route.id}>
                      Route {route.route_number}
                    </option>
                  ))}
                </select>
                <select
                  className="input w-auto py-1 text-xs"
                  value={filterStatus}
                  onChange={(event) => {
                    setFilterStatus(event.target.value);
                    setPage(0);
                  }}
                  aria-label="Filter by status"
                >
                  <option value="">All statuses</option>
                  {STATUSES.map((status) => (
                    <option key={status} value={status}>
                      {status}
                    </option>
                  ))}
                </select>
              </div>
            }
          >
            <AsyncSection state={trips} isEmpty={(data) => data.items.length === 0}>
              {(data) =>
                data.items.length === 0 ? (
                  <EmptyState title="No trips match these filters" />
                ) : (
                  <>
                    <TableShell
                      head={
                        <>
                          <Th>Route</Th>
                          <Th>Scheduled departure</Th>
                          <Th>Actual departure</Th>
                          <Th align="right">Delay</Th>
                          <Th>Status</Th>
                          <Th align="right">Actions</Th>
                        </>
                      }
                    >
                      {data.items.map((trip) => {
                        const tone = STATUS_TONE[trip.status];
                        return (
                          <tr key={trip.id} className="border-b border-slate-100 last:border-0">
                            <Td>Route {routeNumber(trip.route_id)}</Td>
                            <Td>{formatDateTime(trip.scheduled_departure)}</Td>
                            <Td>{formatDateTime(trip.actual_departure)}</Td>
                            <Td align="right">
                              {trip.departure_delay_minutes === null ? (
                                "-"
                              ) : (
                                <span
                                  style={{
                                    color:
                                      trip.departure_delay_minutes > 5
                                        ? "#8f2020"
                                        : trip.departure_delay_minutes > 0
                                          ? "#7a5200"
                                          : "#0b5c0b",
                                  }}
                                >
                                  {trip.departure_delay_minutes > 0 ? "+" : ""}
                                  {trip.departure_delay_minutes}m
                                </span>
                              )}
                            </Td>
                            <Td>
                              <span className="badge" style={{ background: tone.bg, color: tone.text }}>
                                {trip.status}
                              </span>
                            </Td>
                            <Td align="right">
                              <div className="flex justify-end gap-2">
                                <button
                                  type="button"
                                  className="btn btn-secondary px-2 py-1 text-xs"
                                  onClick={() => startEdit(trip)}
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-danger px-2 py-1 text-xs"
                                  onClick={() => handleDelete(trip)}
                                >
                                  Delete
                                </button>
                              </div>
                            </Td>
                          </tr>
                        );
                      })}
                    </TableShell>

                    <div className="mt-4 flex items-center justify-between">
                      <p className="text-sm text-slate-500">
                        {data.total.toLocaleString()} trips - page {page + 1}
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
                )
              }
            </AsyncSection>
          </Card>
        </div>
      </div>

      <div className="mt-4">
        <Card title="Fleet" subtitle="Buses available to assign to trips.">
          <AsyncSection state={buses} isEmpty={(data) => data.items.length === 0}>
            {(data) => (
              <div className="flex flex-wrap gap-2">
                {data.items.map((bus) => (
                  <Pill key={bus.id} tone={bus.active ? "brand" : "neutral"}>
                    {bus.registration_number} - {bus.model} ({bus.capacity} seats)
                  </Pill>
                ))}
              </div>
            )}
          </AsyncSection>
        </Card>
      </div>
    </>
  );
}
