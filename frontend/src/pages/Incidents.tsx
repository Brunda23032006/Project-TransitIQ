import { useState } from "react";
import { api, useApi } from "../services/api";

interface Incident {
  id: number;
  route_id: number | null;
  stop_name: string | null;
  title: string;
  category: string;
  severity: string;
  status: string;
  report_count: number;
  first_reported_at: string;
  last_reported_at: string;
  resolution_notes: string | null;
  is_conflict: boolean;
  conflict_details: string | null;
}

export default function Incidents() {
  const [statusFilter, setStatusFilter] = useState<string>("");
  const incidentsApi = useApi(
    () => api.listIncidents({ status: statusFilter || undefined }),
    [statusFilter],
  );

  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [newStatus, setNewStatus] = useState<string>("");
  const [resolutionNotes, setResolutionNotes] = useState<string>("");

  const handleUpdate = async () => {
    if (!selectedIncident) return;
    try {
      await api.updateIncident(selectedIncident.id, {
        status: newStatus || selectedIncident.status,
        resolution_notes: resolutionNotes || selectedIncident.resolution_notes,
      });
      incidentsApi.reload();
      setSelectedIncident(null);
      alert("Incident status updated successfully!");
    } catch (e: any) {
      alert("Error updating incident: " + e.message);
    }
  };

  const incidents: Incident[] = incidentsApi.data || [];

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Complaint Incidents &amp; Conflict Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Automatically clusters duplicate passenger complaints into incidents and detects outdated information conflicts.
          </p>
        </div>

        {/* Status Filter */}
        <div className="flex items-center gap-2">
          <label className="text-xs font-semibold text-slate-600">Filter Status:</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 shadow-xs"
          >
            <option value="">All Statuses</option>
            <option value="new">New</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="investigating">Investigating</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
            <option value="closed">Closed</option>
          </select>
        </div>
      </div>

      {/* Incidents Table / Cards */}
      <div className="space-y-4">
        {incidentsApi.loading && (
          <div className="flex h-36 items-center justify-center rounded-xl border border-slate-200 bg-white">
            <p className="text-sm text-slate-500">Loading operational incidents...</p>
          </div>
        )}

        {!incidentsApi.loading && incidents.length === 0 && (
          <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500">
            <p className="font-semibold text-slate-700">No active incidents found</p>
            <p className="mt-1 text-xs">
              When duplicate complaints arrive within a 12-hour window on a route, they are clustered here.
            </p>
          </div>
        )}

        {incidents.map((inc) => {
          const isConflict = inc.is_conflict;
          return (
            <div
              key={inc.id}
              className={`rounded-xl border p-5 transition-all bg-white shadow-xs ${
                isConflict ? "border-amber-400 bg-amber-50/15" : "border-slate-200"
              }`}
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-bold text-white">
                      Incident #{inc.id}
                    </span>
                    <span className="rounded-md bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-800 uppercase">
                      {inc.category.replace("_", " ")}
                    </span>
                    <span
                      className={`rounded-md px-2 py-0.5 text-xs font-semibold uppercase ${
                        inc.severity === "critical"
                          ? "bg-red-100 text-red-800"
                          : inc.severity === "high"
                            ? "bg-orange-100 text-orange-800"
                            : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {inc.severity} Severity
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 uppercase">
                      {inc.status.replace("_", " ")}
                    </span>
                  </div>

                  <h3 className="mt-2 text-base font-bold text-slate-900">{inc.title}</h3>

                  <div className="mt-1 flex flex-wrap gap-4 text-xs text-slate-500">
                    <span>
                      <strong>Reports Linked:</strong> {inc.report_count} passenger reports
                    </span>
                    <span>
                      <strong>First Reported:</strong>{" "}
                      {new Date(inc.first_reported_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                    <span>
                      <strong>Latest Activity:</strong>{" "}
                      {new Date(inc.last_reported_at).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit",
                      })}
                    </span>
                  </div>
                </div>

                <button
                  onClick={() => {
                    setSelectedIncident(inc);
                    setNewStatus(inc.status);
                    setResolutionNotes(inc.resolution_notes || "");
                  }}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 shrink-0"
                >
                  Manage Status
                </button>
              </div>

              {/* Information Conflict Warning */}
              {isConflict && (
                <div className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                  <div className="flex items-center gap-2 font-bold">
                    <span>⚠️</span>
                    <span>Information Conflict Detected</span>
                  </div>
                  <p className="mt-1 text-amber-800">
                    Passengers reported outdated timetable board or schedule notice that conflicts with current diversion:
                  </p>
                  <p className="mt-0.5 font-mono text-[11px] bg-white/70 p-2 rounded-md border border-amber-200">
                    {inc.conflict_details}
                  </p>
                </div>
              )}

              {/* Resolution Notes */}
              {inc.resolution_notes && (
                <div className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-700 border border-slate-100">
                  <strong>Resolution Notes:</strong> {inc.resolution_notes}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Edit Incident Modal */}
      {selectedIncident && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">
                Update Incident #{selectedIncident.id}
              </h3>
              <button
                onClick={() => setSelectedIncident(null)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                ✕
              </button>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Operational Status</label>
              <select
                value={newStatus}
                onChange={(e) => setNewStatus(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
              >
                <option value="new">New</option>
                <option value="acknowledged">Acknowledged</option>
                <option value="investigating">Investigating</option>
                <option value="in_progress">In Progress</option>
                <option value="resolved">Resolved</option>
                <option value="closed">Closed</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700">Resolution &amp; Dispatch Notes</label>
              <textarea
                value={resolutionNotes}
                onChange={(e) => setResolutionNotes(e.target.value)}
                rows={4}
                placeholder="Record dispatch actions, driver alerts, or customer communication..."
                className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
              />
            </div>

            <div className="flex justify-end gap-3 border-t border-slate-100 pt-3">
              <button
                onClick={() => setSelectedIncident(null)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                onClick={handleUpdate}
                className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Save Changes
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
