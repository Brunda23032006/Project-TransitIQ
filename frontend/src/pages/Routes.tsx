import { useState } from "react";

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
import { formatDate } from "../components/format";
import { api, describeError, useApi } from "../services/api";
import type { Route } from "../types";

const BLANK = {
  route_number: "",
  route_name: "",
  origin: "",
  destination: "",
  active: true,
};

export default function Routes() {
  const [form, setForm] = useState({ ...BLANK });
  const [editingId, setEditingId] = useState<number | null>(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const routes = useApi(() => api.listRoutes({ search: search || undefined, limit: 200 }), [search]);

  function startEdit(route: Route) {
    setEditingId(route.id);
    setForm({
      route_number: route.route_number,
      route_name: route.route_name,
      origin: route.origin,
      destination: route.destination,
      active: route.active,
    });
    setError(null);
    setNotice(null);
  }

  function cancelEdit() {
    setEditingId(null);
    setForm({ ...BLANK });
    setError(null);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);

    try {
      if (editingId !== null) {
        // route_number is the natural key and is not editable after creation.
        await api.updateRoute(editingId, {
          route_name: form.route_name,
          origin: form.origin,
          destination: form.destination,
          active: form.active,
        });
        setNotice(`Route ${form.route_number} updated.`);
      } else {
        await api.createRoute(form);
        setNotice(`Route ${form.route_number} created.`);
      }
      cancelEdit();
      routes.reload();
    } catch (caught) {
      setError(describeError(caught));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(route: Route) {
    const confirmed = window.confirm(
      `Delete Route ${route.route_number}? All of its trips and feedback are deleted too. This cannot be undone.`,
    );
    if (!confirmed) return;

    try {
      await api.deleteRoute(route.id);
      setNotice(`Route ${route.route_number} deleted.`);
      if (editingId === route.id) cancelEdit();
      routes.reload();
    } catch (caught) {
      setError(describeError(caught));
    }
  }

  return (
    <>
      <PageHeader
        title="Routes"
        description="Create, edit and retire routes. Deleting a route removes its trips and feedback."
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <form className="lg:col-span-1" onSubmit={handleSubmit}>
          <Card title={editingId !== null ? "Edit route" : "New route"}>
            <div className="space-y-3">
              <div>
                <label className="field-label" htmlFor="route_number">
                  Route number
                </label>
                <input
                  id="route_number"
                  className="input"
                  required
                  maxLength={20}
                  placeholder="42"
                  value={form.route_number}
                  disabled={editingId !== null}
                  onChange={(event) => setForm({ ...form, route_number: event.target.value })}
                />
                {editingId !== null && (
                  <p className="mt-1 text-xs text-slate-500">
                    The route number identifies the route and cannot be changed.
                  </p>
                )}
              </div>

              <div>
                <label className="field-label" htmlFor="route_name">
                  Name
                </label>
                <input
                  id="route_name"
                  className="input"
                  required
                  maxLength={150}
                  placeholder="City Centre - University"
                  value={form.route_name}
                  onChange={(event) => setForm({ ...form, route_name: event.target.value })}
                />
              </div>

              <div>
                <label className="field-label" htmlFor="origin">
                  Origin
                </label>
                <input
                  id="origin"
                  className="input"
                  required
                  maxLength={120}
                  value={form.origin}
                  onChange={(event) => setForm({ ...form, origin: event.target.value })}
                />
              </div>

              <div>
                <label className="field-label" htmlFor="destination">
                  Destination
                </label>
                <input
                  id="destination"
                  className="input"
                  required
                  maxLength={120}
                  value={form.destination}
                  onChange={(event) => setForm({ ...form, destination: event.target.value })}
                />
              </div>

              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={form.active}
                  onChange={(event) => setForm({ ...form, active: event.target.checked })}
                />
                Active
              </label>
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
                {saving ? "Saving..." : editingId !== null ? "Save changes" : "Create route"}
              </button>
              {editingId !== null && (
                <button type="button" className="btn btn-secondary" onClick={cancelEdit}>
                  Cancel
                </button>
              )}
            </div>
          </Card>
        </form>

        <div className="lg:col-span-2">
          <Card
            title="All routes"
            action={
              <input
                type="search"
                className="input w-auto"
                placeholder="Search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                aria-label="Search routes"
              />
            }
          >
            <AsyncSection state={routes} isEmpty={(data) => data.items.length === 0}>
              {(data) =>
                data.items.length === 0 ? (
                  <EmptyState title="No routes found" />
                ) : (
                  <TableShell
                    head={
                      <>
                        <Th>Route</Th>
                        <Th>From</Th>
                        <Th>To</Th>
                        <Th>Status</Th>
                        <Th>Created</Th>
                        <Th align="right">Actions</Th>
                      </>
                    }
                  >
                    {data.items.map((route) => (
                      <tr key={route.id} className="border-b border-slate-100 last:border-0">
                        <Td>
                          <span className="font-semibold">{route.route_number}</span>
                          <span className="block text-xs text-slate-500">{route.route_name}</span>
                        </Td>
                        <Td>{route.origin}</Td>
                        <Td>{route.destination}</Td>
                        <Td>
                          <Pill tone={route.active ? "brand" : "neutral"}>
                            {route.active ? "Active" : "Inactive"}
                          </Pill>
                        </Td>
                        <Td>{formatDate(route.created_at)}</Td>
                        <Td align="right">
                          <div className="flex justify-end gap-2">
                            <button
                              type="button"
                              className="btn btn-secondary px-2 py-1 text-xs"
                              onClick={() => startEdit(route)}
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger px-2 py-1 text-xs"
                              onClick={() => handleDelete(route)}
                            >
                              Delete
                            </button>
                          </div>
                        </Td>
                      </tr>
                    ))}
                  </TableShell>
                )
              }
            </AsyncSection>
          </Card>
        </div>
      </div>
    </>
  );
}
