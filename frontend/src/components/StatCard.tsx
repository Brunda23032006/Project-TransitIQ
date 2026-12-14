import { formatChange } from "./format";

/** A headline number with an optional change indicator and hint. */
export default function StatCard({
  label,
  value,
  hint,
  change,
  tone = "neutral",
}: {
  label: string;
  value: string;
  hint?: string;
  change?: number | null;
  /** "inverse" means a rising number is bad, e.g. complaint counts. */
  tone?: "neutral" | "inverse";
}) {
  const hasChange = change !== null && change !== undefined;
  const isGood = hasChange ? (tone === "inverse" ? change! < 0 : change! > 0) : false;
  const changeColor = !hasChange || change === 0 ? "#64748b" : isGood ? "#047857" : "#b91c1c";

  return (
    <div className="card p-4">
      <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">{label}</p>
      <p className="tabular mt-2 text-2xl font-semibold text-slate-900">{value}</p>
      <div className="mt-1 flex items-center gap-2">
        {hasChange && (
          <span className="tabular text-xs font-semibold" style={{ color: changeColor }}>
            {formatChange(change)}
          </span>
        )}
        {hint && <span className="text-xs text-slate-500">{hint}</span>}
      </div>
    </div>
  );
}
