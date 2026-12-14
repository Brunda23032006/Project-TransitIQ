import { NavLink } from "react-router-dom";

import { api, useApi } from "../services/api";

export const NAV_SECTIONS = [
  {
    heading: "Passenger Hub",
    items: [
      { to: "/planner", label: "Journey Planner & Map" },
      { to: "/assistant", label: "AI Transport Assistant" },
      { to: "/submit", label: "Submit Feedback" },
    ],
  },
  {
    heading: "Operations & Intelligence",
    items: [
      { to: "/", label: "Dashboard Overview", end: true },
      { to: "/diversions", label: "Dynamic Diversions" },
      { to: "/incidents", label: "Incidents & Conflicts" },
      { to: "/complaints", label: "Complaint Explorer" },
      { to: "/routes-analytics", label: "Route Analytics" },
    ],
  },
  {
    heading: "Fleet Management",
    items: [
      { to: "/routes", label: "Routes & Stops" },
      { to: "/trips", label: "Trips & Schedule" },
    ],
  },
];

const SIDEBAR_BACKGROUND = "#14213d";

function AIIndicator() {
  const status = useApi(() => api.aiStatus(), []);

  if (status.loading || status.error || !status.data) return null;

  const usingModel = status.data.active_strategy === "model";
  return (
    <div className="rounded-lg border border-white/10 bg-white/5 px-3 py-2.5">
      <div className="flex items-center gap-2">
        <span
          aria-hidden
          className="h-2 w-2 rounded-full"
          style={{ background: usingModel ? "#0ca30c" : "#fab219" }}
        />
        <span className="text-xs font-semibold text-white">
          {usingModel ? "AI classifier active" : "Keyword rules"}
        </span>
      </div>
      <p className="mt-1 text-[11px] leading-snug text-white/55">
        {usingModel
          ? "Comments are categorised by the trained model."
          : "Model unavailable - comments fall back to keyword rules."}
      </p>
    </div>
  );
}

/**
 * The navigation column. Rendered once as the fixed desktop sidebar and again
 * inside the mobile drawer; `onNavigate` lets the drawer close itself.
 */
export default function Sidebar({
  onNavigate,
  className = "",
}: {
  onNavigate?: () => void;
  className?: string;
}) {
  return (
    <aside className={`flex flex-col ${className}`} style={{ background: SIDEBAR_BACKGROUND }}>
      <div className="px-5 py-5">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-500 font-bold text-white text-xs">
            TQ
          </div>
          <p className="text-lg font-bold text-white tracking-tight">TransitIQ</p>
        </div>
        <p className="mt-1 text-[11px] text-white/60">AI Transport Intelligence</p>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
        {NAV_SECTIONS.map((section) => (
          <div key={section.heading}>
            <p className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-white/40 uppercase">
              {section.heading}
            </p>
            <ul className="space-y-0.5">
              {section.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    onClick={onNavigate}
                    className={({ isActive }) =>
                      [
                        "block rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                        isActive
                          ? "bg-white/12 text-white"
                          : "text-white/65 hover:bg-white/8 hover:text-white",
                      ].join(" ")
                    }
                  >
                    {item.label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      <div className="px-3 pb-4">
        <AIIndicator />
      </div>
    </aside>
  );
}
