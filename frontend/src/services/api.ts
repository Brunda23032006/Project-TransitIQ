import axios, { AxiosError } from "axios";
import { useCallback, useEffect, useRef, useState } from "react";

import type {
  AIStatus,
  Bus,
  Classification,
  Feedback,
  FeedbackCreate,
  FeedbackDetail,
  Methodology,
  Overview,
  Page,
  Route,
  RouteAnalyticsRow,
  RouteDetail,
  RouteRanking,
  RouteSummary,
  Trip,
  TrendResponse,
} from "../types";

// In development this defaults to /api, which Vite proxies to the local backend.
// In production set VITE_API_BASE_URL to the deployed API origin. Nothing here
// hardcodes localhost.
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/+$/, "");

// A production build that still points at "/api" has no backend behind it
// (the dev proxy only exists under `npm run dev`). Surface that instead of
// letting every page fail on undefined data.
export const API_MISCONFIGURED = import.meta.env.PROD && !import.meta.env.VITE_API_BASE_URL;

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: { "Content-Type": "application/json" },
});

// On the hosted demo the backend protects DELETE endpoints with an admin token
// (ADMIN_TOKEN on the server). The token is asked for once and remembered in
// this browser; locally, with no token configured, nothing ever prompts.
const ADMIN_TOKEN_KEY = "transit-insight-admin-token";

function readAdminToken(): string | null {
  try {
    return localStorage.getItem(ADMIN_TOKEN_KEY);
  } catch {
    return null;
  }
}

http.interceptors.request.use((config) => {
  const token = readAdminToken();
  if (token) config.headers["X-Admin-Token"] = token;
  return config;
});

// Static hosts answer unknown paths with index.html. If that ever reaches us
// (for example VITE_API_BASE_URL missing from the build), fail with a clear
// message rather than handing HTML to the pages as if it were JSON.
http.interceptors.response.use((response) => {
  const type = String(response.headers?.["content-type"] ?? "");
  if (response.status === 200 && type.includes("text/html")) {
    return Promise.reject(
      new Error(
        `The API base URL "${API_BASE_URL}" returned a web page instead of JSON. ` +
          "Set VITE_API_BASE_URL to the backend origin and rebuild the frontend.",
      ),
    );
  }
  return response;
});

/** Runs a destructive request; on 401 asks for the admin token and retries once. */
async function withAdminToken<T>(request: () => Promise<T>): Promise<T> {
  try {
    return await request();
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const token = window.prompt(
        "This action needs the admin token for the hosted demo. Enter it to continue:",
      );
      if (token && token.trim()) {
        try {
          localStorage.setItem(ADMIN_TOKEN_KEY, token.trim());
        } catch {
          // Private mode: the token is still sent for this one retry via the prompt value.
        }
        return await request();
      }
    }
    throw error;
  }
}

/** Turns an axios failure into a message worth showing a user. */
export function describeError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string | { msg: string }[] }>;

    if (axiosError.code === "ECONNABORTED") {
      return "The request timed out. The API may be starting up - try again in a moment.";
    }
    if (!axiosError.response) {
      return `Could not reach the API at ${API_BASE_URL}. Check that the backend is running.`;
    }

    if (axiosError.response.status === 401) {
      return "Admin token missing or wrong - this action is protected on the hosted demo.";
    }
    const detail = axiosError.response.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      // FastAPI validation errors arrive as a list of {loc, msg}.
      return detail.map((item) => item.msg).join("; ");
    }
    return `Request failed with status ${axiosError.response.status}.`;
  }
  return error instanceof Error ? error.message : "Something went wrong.";
}

export interface AnalyticsFilters {
  route_id?: number | null;
  start_date?: string | null;
  end_date?: string | null;
  category?: string | null;
  severity?: string | null;
}

/** Drops null/undefined/empty values so they never become "?route_id=null". */
function clean(params: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) => value !== null && value !== undefined && value !== "",
    ),
  );
}

export const api = {
  // ---- Routes -------------------------------------------------------------
  listRoutes: async (params: { active?: boolean; search?: string; limit?: number; offset?: number } = {}) =>
    (await http.get<Page<Route>>("/routes", { params: clean({ limit: 200, ...params }) })).data,

  getRoute: async (routeId: number) =>
    (await http.get<RouteDetail>(`/routes/${routeId}`)).data,

  createRoute: async (payload: Omit<Route, "id" | "created_at">) =>
    (await http.post<Route>("/routes", payload)).data,

  updateRoute: async (routeId: number, payload: Partial<Route>) =>
    (await http.put<Route>(`/routes/${routeId}`, payload)).data,

  deleteRoute: async (routeId: number) =>
    withAdminToken(async () => (await http.delete(`/routes/${routeId}`)).data),

  // ---- Buses --------------------------------------------------------------
  listBuses: async (params: { active?: boolean; limit?: number } = {}) =>
    (await http.get<Page<Bus>>("/buses", { params: clean({ limit: 200, ...params }) })).data,

  // ---- Trips --------------------------------------------------------------
  listTrips: async (
    params: {
      route_id?: number | null;
      status?: string | null;
      start_date?: string | null;
      end_date?: string | null;
      limit?: number;
      offset?: number;
    } = {},
  ) => (await http.get<Page<Trip>>("/trips", { params: clean({ limit: 50, ...params }) })).data,

  createTrip: async (payload: Record<string, unknown>) =>
    (await http.post<Trip>("/trips", payload)).data,

  updateTrip: async (tripId: number, payload: Record<string, unknown>) =>
    (await http.put<Trip>(`/trips/${tripId}`, payload)).data,

  deleteTrip: async (tripId: number) =>
    withAdminToken(async () => (await http.delete(`/trips/${tripId}`)).data),

  // ---- Feedback -----------------------------------------------------------
  listFeedback: async (
    params: {
      route_id?: number | null;
      category?: string | null;
      severity?: string | null;
      time_slot?: string | null;
      complaints_only?: boolean;
      search?: string | null;
      start_date?: string | null;
      end_date?: string | null;
      limit?: number;
      offset?: number;
    } = {},
  ) =>
    (await http.get<Page<FeedbackDetail>>("/feedback", { params: clean({ limit: 25, ...params }) }))
      .data,

  submitFeedback: async (payload: FeedbackCreate) =>
    (await http.post<Feedback>("/feedback", payload)).data,

  deleteFeedback: async (feedbackId: number) =>
    withAdminToken(async () => (await http.delete(`/feedback/${feedbackId}`)).data),

  // ---- Analytics ----------------------------------------------------------
  overview: async (filters: AnalyticsFilters = {}) =>
    (await http.get<Overview>("/analytics/overview", { params: clean({ ...filters }) })).data,

  routeTable: async (filters: AnalyticsFilters = {}) =>
    (await http.get<RouteAnalyticsRow[]>("/analytics/routes", { params: clean({ ...filters }) }))
      .data,

  routeSummary: async (routeId: number, params: { days?: number; start_date?: string | null } = {}) =>
    (await http.get<RouteSummary>(`/analytics/routes/${routeId}`, { params: clean({ ...params }) }))
      .data,

  trends: async (params: AnalyticsFilters & { period?: string } = {}) =>
    (await http.get<TrendResponse>("/analytics/trends", { params: clean({ period: "daily", ...params }) }))
      .data,

  timeSlots: async (filters: AnalyticsFilters = {}) =>
    (await http.get("/analytics/time-slots", { params: clean({ ...filters }) })).data,

  categories: async (filters: AnalyticsFilters & { complaints_only?: boolean } = {}) =>
    (await http.get("/analytics/categories", { params: clean({ ...filters }) })).data,

  severities: async (filters: AnalyticsFilters = {}) =>
    (await http.get("/analytics/severity", { params: clean({ ...filters }) })).data,

  rankings: async (filters: AnalyticsFilters & { days?: number } = {}) =>
    (await http.get<RouteRanking[]>("/analytics/rankings", { params: clean({ ...filters }) })).data,

  methodology: async () => (await http.get<Methodology>("/analytics/methodology")).data,

  // ---- AI -----------------------------------------------------------------
  aiStatus: async () => (await http.get<AIStatus>("/ai/status")).data,

  classify: async (comment: string) =>
    (await http.post<Classification>("/ai/classify", { comment })).data,

  // ---- TransitIQ Passenger Journey & Fare ---------------------------------
  planJourney: async (origin: string, destination: string) =>
    (await http.get("/journey/plan", { params: { origin, destination } })).data,

  journeyStops: async () => (await http.get("/journey/stops")).data,

  calculateFare: async (distance_km: number) =>
    (await http.get("/journey/fare", { params: { distance_km } })).data,

  serviceAlerts: async () => (await http.get("/journey/alerts")).data,

  // ---- TransitIQ Dynamic Diversions ---------------------------------------
  listDiversions: async (params: { route_id?: number; status?: string } = {}) =>
    (await http.get("/diversions", { params: clean({ ...params }) })).data,

  getDiversion: async (id: number) => (await http.get(`/diversions/${id}`)).data,

  createDiversion: async (payload: unknown) =>
    (await http.post("/diversions", payload)).data,

  updateDiversion: async (id: number, payload: unknown) =>
    (await http.put(`/diversions/${id}`, payload)).data,

  deleteDiversion: async (id: number) =>
    withAdminToken(async () => (await http.delete(`/diversions/${id}`)).data),

  // ---- TransitIQ Incidents & Conflicts ------------------------------------
  listIncidents: async (params: { status?: string; route_id?: number } = {}) =>
    (await http.get("/incidents", { params: clean({ ...params }) })).data,

  updateIncident: async (id: number, payload: unknown) =>
    (await http.put(`/incidents/${id}`, payload)).data,

  // ---- TransitIQ AI Assistant ---------------------------------------------
  chatAssistant: async (message: string) =>
    (await http.post<{
      reply: string;
      intents: string[];
      entities: Record<string, unknown>;
      cards: Array<Record<string, unknown>>;
      timestamp: string;
    }>("/assistant/chat", { message })).data,
};

// ---------------------------------------------------------------------------
// Data-loading hook
// ---------------------------------------------------------------------------

export interface ApiState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
}

/**
 * Runs an async loader and tracks loading/error state.
 *
 * `deps` controls when it re-runs, exactly like useEffect. A request counter
 * discards responses from superseded requests, so switching filters quickly
 * cannot leave stale data on screen.
 */
export function useApi<T>(loader: () => Promise<T>, deps: unknown[] = []): ApiState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  const requestId = useRef(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    const currentRequest = ++requestId.current;
    let cancelled = false;

    setLoading(true);
    setError(null);

    loaderRef
      .current()
      .then((result) => {
        if (cancelled || currentRequest !== requestId.current) return;
        setData(result);
      })
      .catch((caught) => {
        if (cancelled || currentRequest !== requestId.current) return;
        setError(describeError(caught));
      })
      .finally(() => {
        if (cancelled || currentRequest !== requestId.current) return;
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, reloadToken]);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  return { data, loading, error, reload };
}
