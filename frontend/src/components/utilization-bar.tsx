import { cn } from "@/lib/utils";
import type { ApiUtilization } from "@/lib/types";

/** Trend tone for a derived utilization %:
 *  <70 under-allocated · ≤85 healthy (green) · 86–100 amber · >100 over (red). */
function tone(pct: number) {
  if (pct > 100) return { bar: "bg-rose-500", text: "text-rose-600", label: "Over" as const };
  if (pct >= 86) return { bar: "bg-amber-500", text: "text-amber-600", label: "High" as const };
  if (pct < 70) return { bar: "bg-sky-400", text: "text-sky-600", label: "Under" as const };
  return { bar: "bg-emerald-500", text: "text-emerald-600", label: "Healthy" as const };
}

/**
 * Shows the AI-derived utilization next to the manual allocation, with a
 * trend-colored bar, an "override" tag when the manual value is pinned, and a
 * hover breakdown of effort by project.
 */
export function UtilizationBar({ util }: { util: ApiUtilization | null }) {
  if (!util || util.derivedPct == null) {
    return <span className="text-xs text-neutral-300">—</span>;
  }
  const pct = util.derivedPct;
  const t = tone(pct);
  const width = Math.max(0, Math.min(100, pct));
  const byProject = util.byProject ?? [];

  return (
    <div className="group/util relative flex items-center gap-2">
      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-neutral-100">
        <div className={cn("h-full rounded-full transition-all", t.bar)} style={{ width: `${width}%` }} />
      </div>
      <span className={cn("text-xs font-semibold tabular-nums", t.text)}>{pct}%</span>

      {util.manual ? (
        <span
          className="badge border border-neutral-200 bg-neutral-50 text-[10px] font-medium text-neutral-500"
          title={`Manual allocation pinned at ${util.manualPct}%`}
        >
          manual override
        </span>
      ) : null}

      {byProject.length > 0 ? (
        <div className="pointer-events-none absolute left-0 top-full z-20 mt-1.5 hidden w-56 rounded-lg border border-line bg-white p-2.5 text-left shadow-lg group-hover/util:block">
          <div className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-neutral-400">
            Effort by project
          </div>
          <ul className="space-y-1">
            {byProject.map((p, i) => (
              <li key={`${p.projectName}-${i}`} className="text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate font-medium text-neutral-700">{p.projectName}</span>
                  <span className="shrink-0 tabular-nums text-neutral-500">{p.effortPct}%</span>
                </div>
                {p.rationale ? (
                  <p className="mt-0.5 leading-snug text-neutral-400">{p.rationale}</p>
                ) : null}
              </li>
            ))}
          </ul>
          {util.manual ? (
            <p className="mt-2 border-t border-line pt-1.5 text-[10px] text-neutral-400">
              Manual allocation: {util.manualPct}% (override)
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
