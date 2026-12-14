import { useState } from "react";
import { api, useApi } from "../services/api";
import TransitMap, { MapStop } from "../components/TransitMap";

interface Diversion {
  id: number;
  route_id: number;
  route_number?: string;
  route_name?: string;
  title: string;
  reason: string;
  diversion_type: string;
  status: string;
  start_time: string;
  end_time: string;
  summary: string;
  extra_distance_km: number;
  extra_duration_min: number;
  skipped_stops: Array<{
    id: number;
    stop_id: number;
    stop_name: string;
    alternative_stop_name?: string | null;
    notes?: string | null;
  }>;
  temporary_stops: Array<{
    id: number;
    stop_name: string;
    sequence: number;
    latitude: number;
    longitude: number;
    address?: string | null;
  }>;
}

export default function Diversions() {
  const diversionsApi = useApi(() => api.listDiversions(), []);
  const routesApi = useApi(() => api.listRoutes({ limit: 100 }), []);

  const [showModal, setShowModal] = useState(false);
  const [selectedRouteId, setSelectedRouteId] = useState<number | "">("");
  const [title, setTitle] = useState("");
  const [reason, setReason] = useState("");
  const [diversionType, setDiversionType] = useState("festival");
  const [status, setStatus] = useState("active");
  const [startTime, setStartTime] = useState(new Date().toISOString().slice(0, 16));
  const [endTime, setEndTime] = useState(
    new Date(Date.now() + 24 * 3600 * 1000).toISOString().slice(0, 16),
  );
  const [summary, setSummary] = useState("");
  const [extraDuration, setExtraDuration] = useState(10);
  const [extraDistance, setExtraDistance] = useState(2.0);

  const [skippedStopName, setSkippedStopName] = useState("");
  const [alternativeStop, setAlternativeStop] = useState("");
  const [skippedStopsList, setSkippedStopsList] = useState<
    Array<{ stop_id: number; stop_name: string; alternative_stop_name: string }>
  >([]);

  const [activePreviewDiv, setActivePreviewDiv] = useState<Diversion | null>(null);

  const handleAddSkipped = () => {
    if (!skippedStopName.trim()) return;
    setSkippedStopsList((prev) => [
      ...prev,
      {
        stop_id: Date.now(),
        stop_name: skippedStopName.trim(),
        alternative_stop_name: alternativeStop.trim() || "City Bus Stand (CBS)",
      },
    ]);
    setSkippedStopName("");
    setAlternativeStop("");
  };

  const handleCreate = async () => {
    if (!selectedRouteId || !title.trim() || !reason.trim()) {
      alert("Please fill in route, title, and reason.");
      return;
    }

    try {
      await api.createDiversion({
        route_id: Number(selectedRouteId),
        title,
        reason,
        diversion_type: diversionType,
        status,
        start_time: new Date(startTime).toISOString(),
        end_time: new Date(endTime).toISOString(),
        summary: summary || reason,
        extra_distance_km: Number(extraDistance),
        extra_duration_min: Number(extraDuration),
        skipped_stops: skippedStopsList,
        temporary_stops: [],
      });
      setShowModal(false);
      diversionsApi.reload();
      alert("Diversion created successfully and propagated to passenger systems!");
    } catch (e: any) {
      alert("Failed to create diversion: " + e.message);
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Are you sure you want to cancel and delete this diversion?")) return;
    try {
      await api.deleteDiversion(id);
      diversionsApi.reload();
      if (activePreviewDiv?.id === id) setActivePreviewDiv(null);
    } catch (e: any) {
      alert("Error deleting diversion: " + e.message);
    }
  };

  const diversions: Diversion[] = diversionsApi.data || [];

  // Generate preview map stops
  const previewStops: MapStop[] = activePreviewDiv
    ? [
        {
          stop_name: "City Bus Stand (CBS)",
          latitude: 12.3086,
          longitude: 76.6531,
          sequence: 1,
        },
        ...activePreviewDiv.skipped_stops.map((s, idx) => ({
          stop_name: s.stop_name,
          sequence: idx + 2,
          is_skipped: true,
          alternative_stop: s.alternative_stop_name,
          latitude: 12.3052 + idx * 0.003,
          longitude: 76.6552 + idx * 0.004,
        })),
        ...activePreviewDiv.temporary_stops.map((ts) => ({
          stop_name: ts.stop_name,
          sequence: ts.sequence,
          is_temporary: true,
          latitude: ts.latitude,
          longitude: ts.longitude,
          address: ts.address,
        })),
      ]
    : [];

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Top Header */}
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Dynamic Diversion Management
          </h1>
          <p className="text-sm text-slate-500">
            Create, schedule, and publish temporary route diversions for festivals, roadworks, and processions.
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-blue-700 transition-colors"
        >
          <span>+</span> Create New Diversion
        </button>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Diversion List */}
        <div className="space-y-4 lg:col-span-7">
          <h2 className="text-base font-semibold text-slate-900">
            Current &amp; Scheduled Diversions ({diversions.length})
          </h2>

          {diversionsApi.loading && (
            <div className="flex h-36 items-center justify-center rounded-xl border border-slate-200 bg-white">
              <p className="text-sm text-slate-500">Loading route diversions...</p>
            </div>
          )}

          {!diversionsApi.loading && diversions.length === 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500">
              <p className="font-semibold text-slate-700">No active or scheduled diversions</p>
              <p className="mt-1 text-xs">All Mysore bus routes are running on standard paths.</p>
            </div>
          )}

          {diversions.map((d) => {
            const isSelected = activePreviewDiv?.id === d.id;
            const isActive = d.status === "active";
            return (
              <div
                key={d.id}
                className={`rounded-xl border p-5 transition-all ${
                  isSelected
                    ? "border-blue-600 bg-blue-50/20 shadow-xs ring-1 ring-blue-600"
                    : "border-slate-200 bg-white"
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <span className="rounded-md bg-blue-600 px-2 py-0.5 text-xs font-bold text-white">
                      Route {d.route_number || d.route_id}
                    </span>
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        isActive
                          ? "bg-amber-100 text-amber-800"
                          : d.status === "scheduled"
                            ? "bg-blue-100 text-blue-800"
                            : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      {d.status.toUpperCase()}
                    </span>
                    <span className="text-xs text-slate-400 capitalize">({d.diversion_type})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setActivePreviewDiv(d)}
                      className="text-xs font-semibold text-blue-600 hover:text-blue-800"
                    >
                      Preview Map
                    </button>
                    <button
                      onClick={() => handleDelete(d.id)}
                      className="text-xs font-semibold text-red-600 hover:text-red-800"
                    >
                      Delete
                    </button>
                  </div>
                </div>

                <h3 className="mt-2 text-base font-bold text-slate-900">{d.title}</h3>
                <p className="mt-1 text-xs text-slate-600 leading-relaxed">{d.reason}</p>

                {d.summary && (
                  <p className="mt-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700 border border-slate-100">
                    <strong>Rerouting summary:</strong> {d.summary}
                  </p>
                )}

                {/* Skipped Stops */}
                {d.skipped_stops.length > 0 && (
                  <div className="mt-3">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-red-700">
                      Skipped Stops ({d.skipped_stops.length}):
                    </span>
                    <div className="mt-1 flex flex-wrap gap-2">
                      {d.skipped_stops.map((s) => (
                        <span
                          key={s.id}
                          className="rounded-md border border-red-200 bg-red-50 px-2 py-1 text-xs text-red-800"
                        >
                          <s>{s.stop_name}</s>
                          {s.alternative_stop_name && (
                            <span className="ml-1 text-emerald-700 font-semibold">
                              ➜ {s.alternative_stop_name}
                            </span>
                          )}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                <div className="mt-4 flex flex-wrap gap-4 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                  <span>
                    <strong>Valid from:</strong> {new Date(d.start_time).toLocaleString()}
                  </span>
                  <span>
                    <strong>Valid until:</strong> {new Date(d.end_time).toLocaleString()}
                  </span>
                  <span>
                    <strong>Impact:</strong> +{d.extra_duration_min} min, +{d.extra_distance_km} km
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Diversion Map Preview */}
        <div className="space-y-4 lg:col-span-5">
          <h2 className="text-base font-semibold text-slate-900">
            Diversion Path &amp; Skipped Stop Map
          </h2>
          <TransitMap
            stops={previewStops}
            height="460px"
            diversionActive={Boolean(activePreviewDiv)}
          />
          {activePreviewDiv ? (
            <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-600">
              <p className="font-bold text-slate-900">
                Visualizing: {activePreviewDiv.title} (Route {activePreviewDiv.route_number})
              </p>
              <p className="mt-1 text-slate-500">
                Red markers indicate skipped boarding stops; amber dashed lines indicate diverted road corridor.
              </p>
            </div>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-4 text-center text-xs text-slate-500">
              Select any diversion on the left to preview its affected route path on the map.
            </div>
          )}
        </div>
      </div>

      {/* Modal: Create Diversion */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-xs">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 shadow-xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-lg font-bold text-slate-900">Publish New Route Diversion</h3>
              <button
                onClick={() => setShowModal(false)}
                className="text-slate-400 hover:text-slate-600 font-bold"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Affected Route</label>
                <select
                  value={selectedRouteId}
                  onChange={(e) => setSelectedRouteId(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                >
                  <option value="">Select bus route...</option>
                  {((routesApi.data as any)?.items || []).map((r: any) => (
                    <option key={r.id} value={r.id}>
                      Route {r.route_number} ({r.route_name})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Diversion Type</label>
                <select
                  value={diversionType}
                  onChange={(e) => setDiversionType(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                >
                  <option value="festival">Festival / Utsava</option>
                  <option value="procession">Procession / Chariot</option>
                  <option value="road_closure">Road Closure</option>
                  <option value="construction">Construction / Pipeline</option>
                  <option value="accident">Accident Clearance</option>
                  <option value="emergency">Emergency Restriction</option>
                  <option value="vip_movement">VIP Movement</option>
                  <option value="traffic_restriction">Traffic Restriction</option>
                </select>
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700">Diversion Title</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Dasara Procession Sayyaji Rao Road Diversion"
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700">Reason &amp; Traffic Notice</label>
                <textarea
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  rows={2}
                  placeholder="Provide operational context for passengers and drivers..."
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Start Time</label>
                <input
                  type="datetime-local"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">End Time</label>
                <input
                  type="datetime-local"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Status</label>
                <select
                  value={status}
                  onChange={(e) => setStatus(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                >
                  <option value="active">Active Immediately</option>
                  <option value="scheduled">Scheduled for Later</option>
                  <option value="draft">Draft</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Extra Delay (minutes)</label>
                <input
                  type="number"
                  value={extraDuration}
                  onChange={(e) => setExtraDuration(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Extra Distance (km)</label>
                <input
                  type="number"
                  step="0.1"
                  value={extraDistance}
                  onChange={(e) => setExtraDistance(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700">Rerouting Summary</label>
                <input
                  type="text"
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  placeholder="e.g. Diverted via MG Road directly to Chamundi Foothills, skipping Palace."
                  className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-sm text-slate-900"
                />
              </div>

              {/* Add Skipped Stop */}
              <div className="sm:col-span-2 rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Add Skipped Stops &amp; Recommended Boarding
                </span>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-12 items-end">
                  <div className="sm:col-span-5">
                    <label className="text-[11px] font-semibold text-slate-600">Skipped Stop Name</label>
                    <input
                      type="text"
                      value={skippedStopName}
                      onChange={(e) => setSkippedStopName(e.target.value)}
                      placeholder="e.g. Mysore Palace"
                      className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-xs bg-white text-slate-900"
                    />
                  </div>
                  <div className="sm:col-span-5">
                    <label className="text-[11px] font-semibold text-slate-600">Alternative Boarding Stop</label>
                    <input
                      type="text"
                      value={alternativeStop}
                      onChange={(e) => setAlternativeStop(e.target.value)}
                      placeholder="e.g. Mysore Zoo (Gate 2)"
                      className="mt-1 w-full rounded-lg border border-slate-300 p-2 text-xs bg-white text-slate-900"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <button
                      type="button"
                      onClick={handleAddSkipped}
                      className="w-full rounded-lg bg-slate-800 p-2 text-xs font-semibold text-white hover:bg-slate-900"
                    >
                      Add Stop
                    </button>
                  </div>
                </div>

                {skippedStopsList.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-2">
                    {skippedStopsList.map((s, idx) => (
                      <span
                        key={idx}
                        className="rounded-md border border-red-200 bg-red-50 px-2 py-1 text-xs text-red-800"
                      >
                        <s>{s.stop_name}</s> ➜ {s.alternative_stop_name}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex justify-end gap-3 border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleCreate}
                className="rounded-lg bg-blue-600 px-5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Publish Diversion
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
