import { useEffect, useState } from "react";
import { api, useApi } from "../services/api";
import TransitMap, { MapStop } from "../components/TransitMap";

interface JourneyOption {
  route_id: number;
  route_number: string;
  route_name: string;
  origin_stop: string;
  destination_stop: string;
  stops_count: number;
  stops: Array<{
    id: number;
    stop_name: string;
    sequence: number;
    latitude: number | null;
    longitude: number | null;
    address: string | null;
    is_skipped?: boolean;
  }>;
  distance_km: number;
  estimated_duration_min: number;
  fare: number;
  has_disruption: boolean;
  disruption?: {
    diversion_id: number;
    title: string;
    reason: string;
    summary: string;
    extra_duration_min: number;
  };
  affected_stops: Array<{
    stop_id: number;
    stop_name: string;
    alternative_stop: string | null;
  }>;
}

export default function JourneyPlanner() {
  const [origin, setOrigin] = useState("City Bus Stand (CBS)");
  const [destination, setDestination] = useState("Chamundi Hill Temple");
  const [selectedJourney, setSelectedJourney] = useState<JourneyOption | null>(null);
  const [journeys, setJourneys] = useState<JourneyOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const stopsApi = useApi(() => api.journeyStops(), []);
  const alertsApi = useApi(() => api.serviceAlerts(), []);

  const POPULAR_DESTINATIONS = [
    { label: "Chamundi Hill", origin: "City Bus Stand (CBS)", dest: "Chamundi Hill Temple" },
    { label: "Infosys Hebbal", origin: "City Bus Stand (CBS)", dest: "Infosys Shobha Gate" },
    { label: "KRS Dam", origin: "City Bus Stand (CBS)", dest: "KRS Dam / Brindavan Gardens" },
    { label: "Railway Station", origin: "City Bus Stand (CBS)", dest: "Mysore Railway Station" },
    { label: "Srirangapatna", origin: "City Bus Stand (CBS)", dest: "Srirangapatna Bus Stand" },
    { label: "Kuvempunagar", origin: "City Bus Stand (CBS)", dest: "Kuvempunagar Bus Depot" },
  ];

  const handleSearch = async (orig = origin, dest = destination) => {
    if (!orig || !dest) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.planJourney(orig, dest);
      setJourneys(res.journeys || []);
      if (res.journeys && res.journeys.length > 0) {
        setSelectedJourney(res.journeys[0]);
      } else {
        setSelectedJourney(null);
      }
    } catch (err: any) {
      setError("Unable to search journey. Please check stop names.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handleSearch();
  }, []);

  const handleSwap = () => {
    const temp = origin;
    setOrigin(destination);
    setDestination(temp);
    handleSearch(destination, temp);
  };

  // Convert selected journey stops to MapStop format
  const mapStops: MapStop[] = selectedJourney
    ? selectedJourney.stops.map((s) => ({
        id: s.id,
        stop_name: s.stop_name,
        sequence: s.sequence,
        latitude: s.latitude,
        longitude: s.longitude,
        address: s.address,
        is_skipped: s.is_skipped,
        alternative_stop: selectedJourney.affected_stops.find((a) => a.stop_id === s.id)
          ?.alternative_stop,
      }))
    : [];

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Mysore Passenger Journey Planner
          </h1>
          <p className="text-sm text-slate-500">
            Real-time route discovery, official fare calculation, and active diversion awareness.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-1 font-medium text-emerald-700 ring-1 ring-emerald-600/20 ring-inset">
            Official Fare: ₹3.50/km (min ₹5.00)
          </span>
        </div>
      </div>

      {/* Active Service Alerts Ticker */}
      {alertsApi.data && alertsApi.data.active_alerts_count > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/80 p-4 text-amber-900 shadow-xs">
          <div className="flex items-start gap-3">
            <span className="text-xl">⚠️</span>
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-amber-900">
                Active Service Disruption Notice ({alertsApi.data.active_alerts_count} Active Diversion)
              </h3>
              {alertsApi.data.alerts.map((al: any) => (
                <div key={al.id} className="mt-1 text-xs text-amber-800">
                  <span className="font-semibold">{al.title}:</span> {al.summary}{" "}
                  {al.skipped_stops.length > 0 && (
                    <span className="font-medium underline">
                      Skipping: {al.skipped_stops.map((s: any) => s.stop_name).join(", ")}.
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Search Bar & Quick Picks */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-12 md:items-end">
          <div className="md:col-span-5">
            <label className="block text-xs font-semibold text-slate-700 uppercase">
              Boarding Stop (Origin)
            </label>
            <input
              type="text"
              list="mysore-stops"
              value={origin}
              onChange={(e) => setOrigin(e.target.value)}
              placeholder="e.g. City Bus Stand (CBS)"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            />
          </div>

          <div className="flex justify-center md:col-span-1 md:pb-2">
            <button
              onClick={handleSwap}
              title="Swap origin and destination"
              className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-slate-600 transition-colors hover:bg-slate-100"
            >
              ⇄
            </button>
          </div>

          <div className="md:col-span-4">
            <label className="block text-xs font-semibold text-slate-700 uppercase">
              Destination Stop
            </label>
            <input
              type="text"
              list="mysore-stops"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              placeholder="e.g. Chamundi Hill Temple"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
            />
            <datalist id="mysore-stops">
              {((stopsApi.data as any[]) || []).map((s: any) => (
                <option key={s.stop_name} value={s.stop_name} />
              ))}
            </datalist>
          </div>

          <div className="md:col-span-2">
            <button
              onClick={() => handleSearch()}
              disabled={loading}
              className="w-full rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? "Searching..." : "Plan Journey"}
            </button>
          </div>
        </div>

        {/* Quick Picks */}
        <div className="mt-3 flex flex-wrap items-center gap-1.5 pt-2 border-t border-slate-100">
          <span className="text-xs text-slate-600 font-medium">Quick Routes:</span>
          {POPULAR_DESTINATIONS.map((dest) => (
            <button
              key={dest.label}
              onClick={() => {
                setOrigin(dest.origin);
                setDestination(dest.dest);
                handleSearch(dest.origin, dest.dest);
              }}
              className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-700 transition-colors hover:bg-blue-50 hover:border-blue-200 hover:text-blue-700"
            >
              {dest.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Content Layout: Options on Left, Map on Right */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Journey Options */}
        <div className="space-y-4 lg:col-span-5">
          <h2 className="text-base font-semibold text-slate-900">
            Available Journeys ({journeys.length})
          </h2>

          {loading && (
            <div className="flex h-48 items-center justify-center rounded-xl border border-slate-200 bg-white">
              <p className="text-sm text-slate-500">Searching routes across Mysore network...</p>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {error}
            </div>
          )}

          {!loading && journeys.length === 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500">
              <p className="font-semibold text-slate-700">No direct bus journey found</p>
              <p className="mt-1 text-xs">
                No active route serves "{origin}" then "{destination}" in that sequence.
                Try searching via City Bus Stand (CBS) interchange.
              </p>
            </div>
          )}

          {journeys.map((j) => {
            const isSelected = selectedJourney?.route_id === j.route_id;
            return (
              <div
                key={j.route_id}
                onClick={() => setSelectedJourney(j)}
                className={`cursor-pointer rounded-xl border p-4 transition-all ${
                  isSelected
                    ? "border-blue-600 bg-blue-50/40 shadow-sm ring-1 ring-blue-600"
                    : "border-slate-200 bg-white hover:border-slate-300"
                }`}
              >
                <div className="flex items-start justify-between">
                  <div>
                    <span className="inline-flex items-center rounded-md bg-blue-600 px-2.5 py-1 text-xs font-bold text-white">
                      Route {j.route_number}
                    </span>
                    <h3 className="mt-1 text-sm font-semibold text-slate-900">{j.route_name}</h3>
                  </div>
                  <div className="text-right">
                    <span className="text-lg font-bold text-slate-900">₹{j.fare.toFixed(2)}</span>
                    <p className="text-[11px] text-slate-600">{j.distance_km} km</p>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2 text-xs text-slate-600 border-t border-slate-100 pt-2.5">
                  <div>
                    <span className="font-medium text-slate-700">Board:</span> {j.origin_stop}
                  </div>
                  <div>
                    <span className="font-medium text-slate-700">Alight:</span> {j.destination_stop}
                  </div>
                  <div>
                    <span className="font-medium text-slate-700">Duration:</span> ~
                    {j.estimated_duration_min} mins
                  </div>
                  <div>
                    <span className="font-medium text-slate-700">Stops:</span> {j.stops_count} stops
                  </div>
                </div>

                {j.has_disruption && (
                  <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                    <p className="font-semibold">⚠️ {j.disruption?.title}</p>
                    <p className="mt-0.5 text-[11px] text-amber-800">{j.disruption?.summary}</p>
                    {j.affected_stops.length > 0 && (
                      <div className="mt-1 text-[11px]">
                        <strong>Skipped stops:</strong>{" "}
                        {j.affected_stops.map((s) => s.stop_name).join(", ")}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Right: Map & Selected Journey Stop Sequence */}
        <div className="space-y-4 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">
              Interactive Route Map &amp; Stops
            </h2>
            {selectedJourney && (
              <span className="text-xs text-slate-500">
                Viewing Route {selectedJourney.route_number} ({selectedJourney.stops_count} stops)
              </span>
            )}
          </div>

          <TransitMap
            stops={mapStops}
            height="440px"
            diversionActive={Boolean(selectedJourney?.has_disruption)}
          />

          {/* Ordered Stops List */}
          {selectedJourney && (
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Stop Sequence &amp; Boarding Points
              </h3>
              <div className="mt-3 max-h-64 overflow-y-auto space-y-2 pr-1">
                {selectedJourney.stops.map((s, idx) => (
                  <div
                    key={s.id}
                    className={`flex items-start gap-3 rounded-lg p-2 text-xs transition-colors ${
                      s.is_skipped
                        ? "bg-red-50 border border-red-200 text-red-900"
                        : "bg-slate-50 hover:bg-slate-100 text-slate-800"
                    }`}
                  >
                    <span
                      className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full font-bold text-[10px] ${
                        s.is_skipped
                          ? "bg-red-600 text-white"
                          : idx === 0
                            ? "bg-green-600 text-white"
                            : idx === selectedJourney.stops.length - 1
                              ? "bg-purple-600 text-white"
                              : "bg-blue-600 text-white"
                      }`}
                    >
                      {s.sequence}
                    </span>
                    <div className="flex-1">
                      <p className="font-semibold">
                        {s.stop_name}{" "}
                        {idx === 0 && <span className="text-green-700">(Boarding)</span>}
                        {idx === selectedJourney.stops.length - 1 && (
                          <span className="text-purple-700">(Final Destination)</span>
                        )}
                        {s.is_skipped && (
                          <span className="ml-1.5 font-bold text-red-700">[SKIPPED]</span>
                        )}
                      </p>
                      {s.address && <p className="text-[11px] text-slate-600">{s.address}</p>}
                      {s.is_skipped && (
                        <p className="mt-1 text-[11px] font-medium text-red-800">
                          Alternative Boarding:{" "}
                          {selectedJourney.affected_stops.find((a) => a.stop_id === s.id)
                            ?.alternative_stop || "City Bus Stand (CBS)"}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
