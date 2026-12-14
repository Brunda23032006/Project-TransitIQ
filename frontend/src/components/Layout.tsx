import { useState } from "react";
import { Outlet } from "react-router-dom";

import Sidebar from "./Sidebar";
import { API_MISCONFIGURED } from "../services/api";

/** App shell: desktop sidebar, mobile drawer, page outlet and footer. */
export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen">
      <Sidebar className="hidden w-60 shrink-0 lg:flex" />

      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-black/45"
            onClick={() => setMobileOpen(false)}
          />
          <Sidebar
            className="absolute inset-y-0 left-0 w-64"
            onNavigate={() => setMobileOpen(false)}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button
            type="button"
            className="btn btn-secondary px-2.5 py-1.5"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <span aria-hidden>☰</span>
          </button>
          <span className="text-sm font-semibold">Transit Insight</span>
        </header>

        <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {API_MISCONFIGURED && (
            <div className="mb-6 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900">
              <strong>This build has no API configured.</strong> Set{" "}
              <code className="rounded bg-red-100 px-1">VITE_API_BASE_URL</code> to the backend origin
              (for example <code className="rounded bg-red-100 px-1">https://your-api.onrender.com</code>)
              in the hosting provider and redeploy - Vite inlines it at build time.
            </div>
          )}
          <Outlet />
        </main>

        <footer className="border-t border-slate-200 px-4 py-3 text-xs text-slate-500 sm:px-6 lg:px-8">
          Demo data is generated and labelled as such. See{" "}
          <code className="rounded bg-slate-100 px-1 py-0.5">data/processed/manifest.json</code>{" "}
          for provenance.
        </footer>
      </div>
    </div>
  );
}
