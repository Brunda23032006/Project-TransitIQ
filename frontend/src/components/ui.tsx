import type { ReactNode } from "react";

import { formatChange, healthBand, SEVERITY_STYLES, TREND_STYLES } from "./format";
import type { SeverityKey, TrendStatus } from "../types";

// ---------------------------------------------------------------------------
// Layout primitives
// ---------------------------------------------------------------------------

export function Card({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="card-header">
          <div>
            {title && <h2 className="text-sm font-semibold text-slate-900">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      <div className="card-body">{children}</div>
    </section>
  );
}

export function PageHeader({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-slate-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Badges
// ---------------------------------------------------------------------------

export function SeverityBadge({ severity }: { severity: SeverityKey }) {
  const style = SEVERITY_STYLES[severity];
  return (
    <span className="badge" style={{ background: style.bg, color: style.text }}>
      {severity.charAt(0).toUpperCase() + severity.slice(1)}
    </span>
  );
}

export function TrendBadge({ status, change }: { status: TrendStatus; change?: number | null }) {
  const style = TREND_STYLES[status];
  const showChange = change !== null && change !== undefined && status !== "insufficient_data";
  return (
    <span className="badge" style={{ background: style.bg, color: style.text }}>
      {style.label}
      {showChange && <span className="tabular font-normal">{formatChange(change)}</span>}
    </span>
  );
}

export function HealthBadge({ score }: { score: number | null }) {
  const band = healthBand(score);
  return (
    <span className="badge" style={{ background: band.bg, color: band.text }}>
      {band.label}
    </span>
  );
}

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "brand" }) {
  const styles =
    tone === "brand"
      ? { background: "var(--color-brand-50)", color: "var(--color-brand-700)" }
      : { background: "#f1f5f9", color: "#475569" };
  return (
    <span className="badge" style={styles}>
      {children}
    </span>
  );
}

// ---------------------------------------------------------------------------
// Loading / empty / error states
// ---------------------------------------------------------------------------

export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`skeleton ${className}`} />;
}

export function LoadingCard({ height = 240 }: { height?: number }) {
  return (
    <div className="card p-5">
      <Skeleton className="h-4 w-40" />
      <div className="mt-4" style={{ height }}>
        <Skeleton className="h-full w-full" />
      </div>
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="card border-red-200 bg-red-50 p-5">
      <p className="text-sm font-semibold text-red-900">Could not load this data</p>
      <p className="mt-1 text-sm text-red-800">{message}</p>
      {onRetry && (
        <button type="button" className="btn btn-secondary mt-3" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center">
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      {description && <p className="mt-1 max-w-sm text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/** Wraps a section so loading, error and empty states are handled in one place. */
export function AsyncSection<T>({
  state,
  isEmpty,
  emptyTitle = "No data yet",
  emptyDescription,
  loadingHeight = 240,
  children,
}: {
  state: { data: T | null; loading: boolean; error: string | null; reload: () => void };
  isEmpty?: (data: T) => boolean;
  emptyTitle?: string;
  emptyDescription?: string;
  loadingHeight?: number;
  children: (data: T) => ReactNode;
}) {
  if (state.loading && state.data === null) return <LoadingCard height={loadingHeight} />;
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  if (state.data === null) return <EmptyState title={emptyTitle} description={emptyDescription} />;
  if (isEmpty?.(state.data)) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }
  return <>{children(state.data)}</>;
}

// ---------------------------------------------------------------------------
// Insights
// ---------------------------------------------------------------------------

export function InsightList({ insights }: { insights: { key: string; text: string; tone: string }[] }) {
  if (insights.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No insights yet. The engine only writes one when the underlying sample is large
        enough to support it.
      </p>
    );
  }

  return (
    <ul className="space-y-2.5">
      {insights.map((insight) => {
        const color =
          insight.tone === "negative" ? "#ef4444" : insight.tone === "positive" ? "#10b981" : "#94a3b8";
        return (
          <li key={insight.key} className="flex gap-3">
            <span
              aria-hidden
              className="mt-1.5 h-2 w-2 shrink-0 rounded-full"
              style={{ background: color }}
            />
            <span className="text-sm leading-relaxed text-slate-700">{insight.text}</span>
          </li>
        );
      })}
    </ul>
  );
}

// ---------------------------------------------------------------------------
// Table helpers
// ---------------------------------------------------------------------------

export function TableShell({ head, children }: { head: ReactNode; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px] border-collapse text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs tracking-wide text-slate-500 uppercase">
            {head}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Th({ children, align = "left" }: { children: ReactNode; align?: "left" | "right" }) {
  return (
    <th className={`px-3 py-2.5 font-semibold ${align === "right" ? "text-right" : ""}`}>
      {children}
    </th>
  );
}

export function Td({
  children,
  align = "left",
  className = "",
}: {
  children: ReactNode;
  align?: "left" | "right";
  className?: string;
}) {
  return (
    <td className={`px-3 py-2.5 ${align === "right" ? "tabular text-right" : ""} ${className}`}>
      {children}
    </td>
  );
}
